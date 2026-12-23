"""HTTP routes of the governed layer: Resolution Card and workspace Reset."""

from __future__ import annotations

import json
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse, Response

from controlled_copy.clock import berlin_today
from controlled_copy.errors import UserFacingError
from controlled_copy.governance import rules
from controlled_copy.governance.card import OUTDATED_NOTE, TEMPLATE_ID, CardInput, context_options, run_card
from controlled_copy.governance.seed import default_role, reset_workspace
from controlled_copy.ingestion import frontmatter
from controlled_copy.limits import AccessLimiter
from controlled_copy.logs import log_event
from controlled_copy.purge import remove_uploads
from controlled_copy.studio.actions import StudioError
from controlled_copy.web.deps import SessionDep, WriteDep, wants_json
from controlled_copy.web.routes import json_or_redirect, notice, owned_notebook, render, render_output

router = APIRouter()


def default_context(rows: list, site: str, role: str, as_of: str) -> rules.Context:
    """The context the visitor chose. A chosen site or role is never replaced, so documents
    for another site or role stay excluded even when none of the selected sources mentions
    the chosen value. A missing site is an error when the documents name sites (guessing one
    would apply another site's instructions); a missing role falls back to the demo's default
    role when the documents list it, else to the first role they list."""
    options = context_options(rows)
    if not site:
        if options["sites"]:
            raise StudioError("Choose a site first.", 422)
        site = "all"
    if not role:
        roles = options["roles"]
        preferred = default_role()
        role = preferred if preferred in roles else (roles[0] if roles else "")
    try:
        when = date.fromisoformat(as_of or berlin_today())
    except ValueError as exc:
        raise StudioError("Enter the date as YYYY-MM-DD.", 422) from exc
    return rules.Context(site=site, role=role, as_of=when)


@router.post("/notebooks/{notebook_id}/studio/resolution-card")
def resolution_card(
    request: Request,
    notebook_id: str,
    services: WriteDep,
    situation: Annotated[str, Form(max_length=20000)] = "",
    site: Annotated[str, Form(max_length=60)] = "",
    role: Annotated[str, Form(max_length=60)] = "",
    as_of: Annotated[str, Form(max_length=10)] = "",
    source_ids: Annotated[list[str] | None, Form()] = None,
) -> Response:
    notebook = owned_notebook(services, notebook_id)
    if notebook is None:
        return notice(request, "Notebook not found.", 404, "#studio-status")
    rows = services.repo.sources_by_ids(notebook, list(source_ids or []), with_text=True)
    try:
        context = default_context(rows, site.strip(), role.strip(), as_of.strip())
        stored = run_card(services, notebook, CardInput(situation, context), rows)
    except UserFacingError as exc:
        return notice(request, exc.message, exc.status, "#studio-status")
    if wants_json(request):
        return JSONResponse({"output_id": stored.output_id, "output": stored.output})
    return render_output(request, services, notebook, stored.output_id)


CURATED = "Curated documents keep their document control."


@router.get("/sources/{source_id}/document-control")
def document_control_form(request: Request, source_id: str, services: SessionDep) -> Response:
    row = services.repo.owned_source(services.sid, source_id)
    if row is None:
        return notice(request, "Source not found.", 404, "#toast")
    if row["metadata_origin"] == "curated":
        return notice(request, CURATED, 409, "#toast")
    metadata = json.loads(row["metadata_json"] or "{}")
    return render(
        request,
        "governance/edit_form.html",
        {"source_id": source_id, "title": row["title"], "metadata": metadata},
    )


@router.post("/sources/{source_id}/document-control")
def edit_document_control(
    request: Request,
    source_id: str,
    services: WriteDep,
    doc_document_id: Annotated[str, Form(max_length=200)] = "",
    doc_revision: Annotated[str, Form(max_length=200)] = "",
    doc_status: Annotated[str, Form(max_length=200)] = "",
    doc_effective_from: Annotated[str, Form(max_length=200)] = "",
    doc_site: Annotated[str, Form(max_length=200)] = "",
    doc_roles: Annotated[str, Form(max_length=2000)] = "",
) -> Response:
    """Correct a source's document control, or move it through its life (draft, approved,
    obsolete), without uploading it again. Which documents apply is decided over the whole
    notebook, so every Resolution Card in it is marked as outdated, not only those that used
    this source."""
    target = "#edit-doc-status"
    row = services.repo.owned_source(services.sid, source_id)
    notebook = owned_notebook(services, row["notebook_id"]) if row is not None else None
    if row is None or notebook is None:
        return notice(request, "Source not found.", 404, target)
    if row["metadata_origin"] == "curated":
        return notice(request, CURATED, 409, target)
    try:
        typed = frontmatter.from_form(
            {
                "document_id": doc_document_id,
                "revision": doc_revision,
                "status": doc_status,
                "effective_from": doc_effective_from,
                "site": doc_site,
                "applicable_roles": doc_roles,
            }
        )
    except ValueError as exc:
        return notice(request, str(exc), 422, target)
    old: dict[str, Any] | None = json.loads(row["metadata_json"]) if row["metadata_json"] else None
    if typed is not None:
        # Front matter can hold fields the form does not show (title, owner role): keep them.
        typed = {k: v for k, v in (old or {}).items() if k not in frontmatter.FORM_FIELDS} | typed
    marked = 0
    if typed != old:
        warnings = [w for w in json.loads(row["warnings_json"] or "[]") if w != frontmatter.MALFORMED]
        marked = services.repo.set_source_metadata(
            notebook,
            source_id,
            typed,
            "asserted" if typed else "none",
            warnings,
            (TEMPLATE_ID, OUTDATED_NOTE),
        )
        log_event("document_control_changed", session=services.sid, source=source_id, outdated=marked)
    return json_or_redirect(request, {"source_id": source_id, "outdated": marked}, f"/app?nb={notebook.id}")


@router.post("/workspace/reset")
def reset(request: Request, services: WriteDep) -> Response:
    sid = services.sid
    limiter = getattr(request.app.state, "reset_limiter", None)
    if limiter is None:
        limiter = request.app.state.reset_limiter = AccessLimiter(services.settings.resets_per_visitor_hour)
    if limiter.blocked(sid):
        return notice(
            request, "The workspace was reset often in the last hour. Try again later.", 429, "#toast"
        )
    limiter.record_failure(sid)  # counts every attempt
    try:
        notebook, files = reset_workspace(services, sid)
    except UserFacingError as exc:
        return notice(request, exc.message, exc.status, "#toast")
    except Exception as exc:
        log_event("workspace_reset_failed", session=sid, error_type=type(exc).__name__)
        return notice(request, "The workspace could not be reset. Please try again.", 502, "#toast")
    services.repo.checkpoint()
    remove_uploads(services.settings, files)
    log_event("workspace_reset", session=sid, notebook=notebook.id, files=len(files))
    return json_or_redirect(request, {"notebook_id": notebook.id}, f"/app?nb={notebook.id}")
