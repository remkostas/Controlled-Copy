// Controlled Copy: small progressive enhancements on top of htmx.
// No inline scripts (strict CSP); everything here uses textContent, never innerHTML.
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const workspace = () => $(".workspace");

  // Printable page of a Studio output: print on open, and again from its button.
  document.addEventListener("click", (event) => {
    if (event.target.closest("[data-print]")) window.print();
  });

  // Print from the workspace without leaving it: the printable page loads in a hidden frame and
  // opens the print dialog itself. Without the script the link opens that page in a new tab.
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[data-print-frame]");
    if (!link) return;
    event.preventDefault();
    let frame = document.getElementById("print-frame");
    if (!frame) {
      frame = document.createElement("iframe");
      frame.id = "print-frame";
      frame.className = "print-frame";
      frame.title = "Print view";
      frame.setAttribute("aria-hidden", "true");
      frame.tabIndex = -1;
      document.body.append(frame);
    }
    frame.src = link.href;
  });
  document.addEventListener("DOMContentLoaded", () => {
    if (document.body.hasAttribute("data-autoprint")) window.setTimeout(() => window.print(), 300);
  });

  // Notebook switcher submits on change.
  document.addEventListener("change", (event) => {
    const el = event.target;
    if (el.matches("select[data-autosubmit]")) el.form.submit();
    if (el.matches("input[data-select-all]")) {
      shownSourceBoxes().forEach((box) => (box.checked = el.checked));
      updateSelectionCount();
    }
    if (el.matches("input[name='source_ids']")) updateSelectionCount();
    if (el.matches("select[data-fill-target]") && el.value) {
      const target = document.getElementById(el.dataset.fillTarget);
      if (target) {
        target.value = el.value;
        if (target.dataset.counter) updateCounter(target);
      }
    }
  });

  // "Select all" acts on the sources in view, so it never changes one the filter hides.
  const shownSourceBoxes = () => $$(".source:not([hidden]) input[name='source_ids']");

  function updateSelectionCount() {
    const boxes = shownSourceBoxes();
    const checked = boxes.filter((b) => b.checked).length;
    const all = $("input[data-select-all]");
    if (all) {
      all.checked = checked === boxes.length && boxes.length > 0;
      all.indeterminate = checked > 0 && checked < boxes.length;
      const count = all.parentElement.querySelector(".mono");
      if (count) count.textContent = `(${checked}/${boxes.length})`;
    }
  }

  // Filter the source list by name and file type. It only changes what the list shows: a hidden
  // source keeps its selection and is still used for answers, and the status line says so.
  const FILTER_KEY = "cc-source-filter";
  let knownSources = new Set();
  let refreshedList = null;

  const sourceItems = () => $$("#source-list > .source");
  // Capitals, accents and the kind of apostrophe do not matter, and words match in any order. File
  // names from a Mac store "ü" as two characters, so both sides are decomposed before they are
  // compared. Upper case, because it also makes "ß" and "ss" the same.
  const filterText = (text) =>
    text.normalize("NFKD").replace(/\p{M}/gu, "").replace(/[‘’ʼ]/g, "'").toUpperCase();
  const filterWords = () => filterText($("#filter-name").value).split(/\s+/).filter(Boolean);
  const filterActive = () => Boolean($("#filter-type").value) || filterWords().length > 0;

  function matchesFilter(item) {
    const type = $("#filter-type").value;
    const title = filterText($(".source__title span", item).textContent);
    return (!type || item.dataset.type === type) && filterWords().every((word) => title.includes(word));
  }

  function filterStatus(items) {
    const hidden = items.filter((item) => item.hidden);
    const used = hidden.filter((item) => $("input[name='source_ids']", item).checked).length;
    const shown = items.length - hidden.length;
    const count = shown ? `${shown} of ${items.length} shown` : "No matches";
    return used ? `${count}, ${used} hidden still selected` : count;
  }

  function applyFilter(note = "") {
    const items = sourceItems();
    const active = filterActive();
    const status = $("#filter-status");
    const clear = $("[data-clear-filter]");
    const wasActive = !clear.hidden;
    items.forEach((item) => (item.hidden = active && !matchesFilter(item)));
    clear.hidden = !active;
    status.classList.toggle("visually-hidden", !active);
    // Back to the full list there is nothing left to show, but a screen reader still hears it.
    let message = active ? note + filterStatus(items) : "";
    if (!active && wasActive) message = `All ${items.length} sources shown`;
    if (status.textContent !== message) status.textContent = message;
    const all = $(".select-all");
    if (all) {
      all.hidden = active && items.every((item) => item.hidden);
      $("[data-select-all-label]", all).textContent = active ? "Select all shown sources" : "Select all sources";
    }
    updateSelectionCount();
  }

  function clearFilter() {
    $("#filter-name").value = "";
    $("#filter-type").value = "";
    applyFilter();
  }

  // After a page load or an added source: offer the types in this list. The filter stays, and the
  // status line says so when it hides the added source.
  function refreshFilter() {
    const filter = $("#source-filter");
    const list = $("#source-list");
    if (!filter) return;
    if (!list) {
      filter.hidden = true; // no sources, or an error took the place of the list
      return;
    }
    // htmx reports one swap several times: only the first report brings a new list.
    if (list === refreshedList) return;
    refreshedList = list;
    const items = sourceItems();
    const select = $("#filter-type");
    const chosen = select.value;
    const types = [...new Set(items.map((item) => item.dataset.type))].sort((a, b) => a.localeCompare(b, "en"));
    select.replaceChildren(new Option("All types", ""), ...types.map((type) => new Option(type, type)));
    select.value = types.includes(chosen) ? chosen : "";
    filter.hidden = items.length < 2;
    const added = items.filter((item) => !knownSources.has(item.id));
    const missed = filterActive() && !added.every(matchesFilter);
    applyFilter(missed ? "The added source does not match. " : "");
    knownSources = new Set(items.map((item) => item.id));
  }

  document.addEventListener("input", (event) => {
    if (event.target.matches("#filter-name, #filter-type")) applyFilter();
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest("[data-clear-filter]")) return;
    clearFilter();
    // The button is gone, so the focus moves on. On a phone it goes to the menu: the text field
    // would open the keyboard over the list that just came back.
    $(wideLayout() ? "#filter-name" : "#filter-type").focus();
  });

  // Some actions reload the page: deleting a source, saving its document control, a new chat, a new
  // notebook name. The filter is handed to that one reload, so several sources can be handled in a
  // row; any other visit starts with the full list. A reload selects every source again, so the
  // deselected ones are handed over too: a source nobody sees must not come back into the answers.
  document.addEventListener("htmx:beforeOnLoad", (event) => {
    const url = event.detail.xhr.getResponseHeader("HX-Redirect");
    const filter = $("#source-filter");
    if (!url || !filter || !filterActive()) return;
    const notebook = new URL(url, window.location.href).searchParams.get("nb");
    if (notebook !== filter.dataset.notebook) return;
    const deselected = $$("input[name='source_ids']:not(:checked)").map((box) => box.value);
    const state = { notebook, name: $("#filter-name").value, type: $("#filter-type").value, deselected };
    try {
      window.sessionStorage.setItem(FILTER_KEY, JSON.stringify(state));
    } catch (error) {
      // Blocked storage: the reloaded page shows the full list.
    }
  });

  function restoreFilter() {
    const filter = $("#source-filter");
    if (!filter) return;
    let state = null;
    try {
      state = JSON.parse(window.sessionStorage.getItem(FILTER_KEY));
      window.sessionStorage.removeItem(FILTER_KEY);
    } catch (error) {
      return;
    }
    if (!state || state.notebook !== filter.dataset.notebook) return;
    $$("input[name='source_ids']").forEach((box) => (box.checked = !state.deselected.includes(box.value)));
    updateSelectionCount();
    if (filter.hidden) return;
    const items = sourceItems();
    // The last source of the chosen type is gone, so the menu no longer offers it.
    if (state.type && !items.some((item) => item.dataset.type === state.type)) return;
    $("#filter-name").value = state.name;
    $("#filter-type").value = state.type;
    // The last match is gone: the full list says more than an empty one.
    if (!items.some(matchesFilter)) clearFilter();
    else applyFilter();
  }

  // Show or hide a typed access code. The button only appears when this script runs.
  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-reveal]");
    if (!toggle) return;
    const field = document.getElementById(toggle.dataset.reveal);
    if (!field) return;
    const show = field.type === "password";
    field.type = show ? "text" : "password";
    toggle.textContent = show ? "Hide" : "Show";
    toggle.setAttribute("aria-pressed", String(show));
    field.focus();
  });
  document.addEventListener("DOMContentLoaded", () => {
    $$("[data-reveal]").forEach((toggle) => (toggle.hidden = false));
  });

  // Disclosure buttons (paste form, new notebook).
  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-toggle]");
    if (toggle) {
      const target = document.getElementById(toggle.dataset.toggle);
      if (!target) return;
      const open = target.hidden;
      target.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      if (open) {
        const first = target.querySelector("input, textarea");
        if (first) first.focus();
      }
      return;
    }

    const suggestion = event.target.closest(".suggestion");
    if (suggestion) {
      const box = $("#question");
      if (!box || box.disabled) return;
      box.value = suggestion.dataset.question || "";
      updateCounter(box);
      $("#ask-form").requestSubmit();
      return;
    }

    if (event.target.closest("[data-close-viewer]")) {
      closeViewer();
      return;
    }

    const copy = event.target.closest("[data-copy-markdown]");
    if (copy) {
      copyMarkdown(copy);
      return;
    }

    const tab = event.target.closest(".mobile-tabs [data-tab]");
    if (tab) showTab(tab.dataset.tab);
  });

  // "Copy as Markdown": fetch the visitor's own export and put it on the clipboard.
  function toast(message, ok) {
    const box = $("#toast");
    if (!box) return;
    const note = document.createElement("p");
    note.className = ok ? "notice" : "notice notice--error";
    note.setAttribute("role", ok ? "status" : "alert");
    note.textContent = message;
    box.replaceChildren(note);
    window.setTimeout(() => box.replaceChildren(), 8000);
  }

  async function copyMarkdown(button) {
    try {
      const response = await fetch(button.dataset.copyMarkdown, { credentials: "same-origin" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      await navigator.clipboard.writeText(await response.text());
      toast("Copied as Markdown.", true);
    } catch (error) {
      toast(["Copying did not work.", button.dataset.copyFallback].filter(Boolean).join(" "), false);
    }
  }

  function showTab(name) {
    const ws = workspace();
    if (!ws) return;
    ws.dataset.tab = name;
    $$(".mobile-tabs [data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === name)));
  }

  // Source viewer: replaces the source list inside the Sources panel.
  function openViewer() {
    const ws = workspace();
    const browser = $("#source-browser");
    const widening = Boolean(ws) && !ws.classList.contains("is-reading");
    // A citation shows its source even when the panel is collapsed (the stored choice stays).
    if (ws && ws.classList.contains("sources-collapsed")) setCollapsed(ws, "sources", false, false);
    if (ws) {
      withoutAnimation(ws, () => {
        ws.classList.add("is-reading");
        fitPanels(ws);
      });
    }
    if (browser) browser.hidden = true;
    showTab("sources");
    const cited = $("#cited");
    const panelBody = $("#sources-panel .panel__body");
    if (!cited) {
      if (panelBody) panelBody.scrollTop = 0;
      return;
    }
    const center = () => cited.scrollIntoView({ block: "center" });
    center();
    // The reading column widens with an animation and the text reflows while it does, which
    // moves the passage: centre it again once the column has its final width.
    if (widening) {
      let done = false;
      const settle = () => {
        if (done) return;
        done = true;
        ws.removeEventListener("transitionend", onEnd);
        center();
      };
      // Only the column animation counts: transitions of children (a hover colour) bubble here too.
      const onEnd = (event) => {
        if (event.target === ws && event.propertyName === "grid-template-columns") settle();
      };
      ws.addEventListener("transitionend", onEnd);
      setTimeout(settle, 400);
    }
  }

  function closeViewer() {
    const slot = $("#viewer-slot");
    if (slot) slot.replaceChildren();
    const ws = workspace();
    if (ws) {
      withoutAnimation(ws, () => {
        ws.classList.remove("is-reading");
        fitPanels(ws);
      });
    }
    const browser = $("#source-browser");
    if (browser) browser.hidden = false;
    $$(".cite[aria-current]").forEach((c) => c.removeAttribute("aria-current"));
  }

  document.addEventListener("keydown", (event) => {
    // In the name filter Escape first empties the field (or ends an unfinished character).
    if (event.key === "Escape" && event.target.id === "filter-name" && event.target.value) {
      if (event.isComposing) return;
      event.preventDefault();
      event.target.value = "";
      applyFilter();
      return;
    }
    // Escape closes one thing at a time: an open passage first, then the reading view. In a
    // confirmation dialog it only cancels the dialog.
    if (event.key === "Escape" && !(event.target.closest && event.target.closest("dialog"))) {
      if ($("#viewer-slot [data-viewer]")) closeViewer();
      else closeReader();
    }
    const box = event.target;
    if (box.id === "question" && event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (box.value.trim()) $("#ask-form").requestSubmit();
    }
  });

  // Character counter.
  function updateCounter(box) {
    const counter = document.getElementById(box.dataset.counter);
    if (!counter) return;
    const max = Number(counter.dataset.max);
    counter.textContent = `${box.value.length.toLocaleString("en")} / ${max.toLocaleString("en")}`;
    counter.classList.toggle("is-over", box.value.length > max);
    box.style.height = "auto";
    box.style.height = `${Math.min(box.scrollHeight, 160)}px`;
  }
  document.addEventListener("input", (event) => {
    if (event.target.dataset && event.target.dataset.counter) updateCounter(event.target);
    // An edited text is no longer the example it came from.
    const example = event.target.id && $(`select[data-fill-target="${event.target.id}"]`);
    if (example) example.value = "";
  });

  function scrollChat() {
    const log = $("#chat-log");
    if (log) log.scrollTop = log.scrollHeight;
  }

  // htmx lifecycle hooks.
  document.addEventListener("htmx:beforeRequest", (event) => {
    const form = event.detail.elt;
    if (form && form.id === "ask-form") {
      const pending = $("#pending-turn");
      const box = $("#question");
      if (pending && box) {
        $("[data-pending-question]", pending).textContent = box.value;
        pending.hidden = false;
        scrollChat();
      }
    }
    const cite = event.target.closest && event.target.closest(".cite");
    if (cite) {
      $$(".cite[aria-current]").forEach((c) => c.removeAttribute("aria-current"));
      cite.setAttribute("aria-current", "true");
    }
  });

  // Confirmations in the page's own dialog instead of the browser's: the same question, the action
  // named on its button, and Cancel (or Escape) focused first so nothing is deleted by accident.
  document.addEventListener("htmx:confirm", (event) => {
    const dialog = $("#confirm-dialog");
    const question = event.detail.question;
    if (!question || !dialog || typeof dialog.showModal !== "function") return;
    event.preventDefault();
    $("[data-confirm-text]", dialog).textContent = question;
    $("[data-confirm-ok]", dialog).textContent = event.detail.elt.dataset.confirmLabel || "OK";
    dialog.returnValue = "";
    dialog.addEventListener(
      "close",
      () => {
        if (dialog.returnValue === "confirm") event.detail.issueRequest(true);
      },
      { once: true }
    );
    dialog.showModal();
  });

  // A request whose reply never arrived (connection lost, the network changed) swaps nothing,
  // so say so instead of leaving the visitor in front of a page that does not change. The server
  // may still have finished it, so the message does not claim either way. A typed question stays
  // in the box for a retry.
  document.addEventListener("htmx:sendError", () => {
    toast("The connection was interrupted before the reply arrived. Reload the page to see whether it was saved, or try again.", false);
  });

  document.addEventListener("htmx:afterRequest", (event) => {
    const elt = event.detail.elt;
    if (elt && elt.id === "ask-form") {
      const pending = $("#pending-turn");
      if (pending) pending.hidden = true;
      if (event.detail.successful) {
        const box = $("#question");
        box.value = "";
        updateCounter(box);
        const suggestions = $("#suggestions");
        if (suggestions) suggestions.remove();
      }
      scrollChat();
    }
    if (elt && elt.matches && elt.matches("form.file-pick")) {
      const input = $("input[type='file']", elt);
      if (input) input.value = "";
    }
    if (elt && elt.id === "paste-form" && event.detail.successful) {
      elt.reset();
      elt.hidden = true;
      const toggle = $("[data-toggle='paste-form']");
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    }
  });

  document.addEventListener("htmx:afterSwap", (event) => {
    const target = event.detail.target;
    if (!target) return;
    if (target.id === "viewer-slot" && $("[data-viewer]", target)) openViewer();
    if (target.id === "source-list-wrap") {
      refreshFilter();
      const status = $("#add-source-status");
      if (status && event.detail.xhr && event.detail.xhr.status < 300) status.replaceChildren();
      // Typed document-control fields apply to one upload only.
      if (event.detail.xhr && event.detail.xhr.status < 300) {
        $$("#doc-control input, #doc-control select").forEach((field) => (field.value = ""));
      }
    }
    // The first answer makes a chat to start over from: show New chat without a reload.
    if (target.id === "pending-turn" && event.detail.xhr && event.detail.xhr.status < 300) {
      const newChat = $("#new-chat");
      if (newChat) newChat.hidden = false;
    }
    if (target.id === "toast") {
      window.setTimeout(() => target.replaceChildren(), 8000);
    }
    if (target.id === "studio-outputs") {
      const made = event.detail.xhr && event.detail.xhr.status < 300;
      const empty = $("#outputs-empty");
      if (empty) empty.hidden = true;
      // Asked for from the chat: on the phone layout, show the Studio tab where it landed.
      const asker = event.detail.requestConfig && event.detail.requestConfig.elt;
      if (asker && asker.matches("[data-chat-summary]")) showTab("studio");
      // A new output arrives at the top: keep only it open and bring it into view, so it is
      // clear what was just made and an older output is not read by mistake.
      const outputs = $$("details.output", target);
      if (outputs.length) {
        outputs.forEach((output, index) => (output.open = index === 0));
        // Scroll only the Studio panel, never the page (it is locked to the window).
        const panel = target.closest(".panel__body");
        if (panel) {
          panel.scrollTop += outputs[0].getBoundingClientRect().top - panel.getBoundingClientRect().top;
        }
        // On a wide screen the new output also opens large over the chat, where it is seen at once.
        if (made && wideLayout()) openReader(outputs[0]);
      }
    }
  });

  // Reading view: a Studio output opens large over the chat, because the Studio column is narrow
  // and a new output is easy to miss below its buttons. The list in Studio keeps every output,
  // closed while one is read, with that one marked; "Open" shows one again. A citation opens its
  // passage in Sources next to it. Close or Escape return to the chat.
  let readerOpener = null;
  let readerReturn = null;
  let readerWasOpen = false;

  function openReader(output) {
    const reader = $("#output-reader");
    const body = output && $(".output__body", output);
    if (!reader || !body) return;
    const text = (selector) => {
      const el = $(selector, output);
      return el ? el.textContent.trim() : "";
    };
    $(".reader__title", reader).textContent = text(".output__name");
    $(".reader__meta", reader).textContent = [text(".output__subject"), text(".output__meta")]
      .filter(Boolean)
      .join(" · ");
    const copy = body.cloneNode(true);
    $$("[id]", copy).forEach((el) => el.removeAttribute("id"));
    // Open and Delete act on the output in the Studio list, so the copy does not repeat them.
    $$("[data-read-output], [data-delete-output]", copy).forEach((el) => el.remove());
    $(".reader__body", reader).replaceChildren(copy);
    if (window.htmx) window.htmx.process(copy);
    // What it covers cannot be reached by keyboard or screen reader while it is open, and focus
    // goes back to where the visitor was when it closes.
    readerOpener = document.activeElement !== document.body ? document.activeElement : null;
    readerReturn = output;
    readerWasOpen = output.open;
    $$("#studio-outputs details.output").forEach((item) => {
      item.open = false;
      if (item === output) item.setAttribute("aria-current", "true");
      else item.removeAttribute("aria-current");
    });
    $$(".panel--chat > :not(.reader)").forEach((el) => (el.inert = true));
    reader.hidden = false;
    showTab("chat");
    $(".reader__body", reader).scrollTop = 0;
    $("[data-reader-close]", reader).focus();
  }

  function closeReader() {
    const reader = $("#output-reader");
    if (!reader || reader.hidden) return;
    reader.hidden = true;
    $(".reader__body", reader).replaceChildren();
    $$(".panel--chat > :not(.reader)").forEach((el) => (el.inert = false));
    // Studio shows the output that was read as it was before (open after a new output or Open
    // inside it, closed after the list's own Open button). On a phone the visitor came from the
    // Studio tab, so closing goes back to it.
    $$("#studio-outputs details.output[aria-current]").forEach((item) => item.removeAttribute("aria-current"));
    if (readerReturn && readerReturn.isConnected) {
      readerReturn.open = readerWasOpen;
      if (!wideLayout()) showTab("studio");
    }
    // Back to the button that opened it, else to the output in Studio, else to the question.
    const usable = (el) => el && el.isConnected && el.offsetParent !== null;
    const summary = readerReturn && $("summary", readerReturn);
    const question = $("#question");
    const target = [readerOpener, summary, question].find(usable);
    if (target) target.focus();
  }

  // An output was deleted: close it if it was being read, show the empty state after the last one,
  // and keep the keyboard focus in the list, because the button that had it is gone.
  document.addEventListener("htmx:afterRequest", (event) => {
    // The button left the page with its output, so detail.elt names a parent instead.
    const elt = event.detail.requestConfig && event.detail.requestConfig.elt;
    if (!event.detail.successful || !elt || !elt.matches("[data-delete-output]")) return;
    const item = elt.closest(".output-item");
    if (item && readerReturn && item.contains(readerReturn)) closeReader();
    const left = $$("#studio-outputs .output-item").filter((other) => other !== item);
    $("#outputs-empty").hidden = left.length > 0;
    $("#outputs-title").focus();
  });

  document.addEventListener("click", (event) => {
    const open = event.target.closest("[data-read-output]");
    if (open) {
      const item = open.closest(".output-item");
      openReader(open.closest("details.output") || (item && $("details.output", item)));
      return;
    }
    if (event.target.closest("[data-reader-close]")) closeReader();
  });

  // Resizable side panels on wide layouts: drag the inner edge of Sources or Studio, or focus
  // it and use the arrow keys; double-click resets. The chat always keeps CHAT_MIN pixels.
  // Widths are a per-browser convenience, so storage failures are ignored. Sources has one
  // width for its list and an open source once the visitor sets it, so opening a passage, a
  // new chat or another notebook keeps the layout; until then an open source gets the wider
  // reading default.
  const WIDTHS_KEY = "cc-panel-widths";
  const SIDE_MIN = 224;
  const CHAT_MIN = 352;
  const KEY_STEP = 24;

  function storedWidths() {
    try {
      return JSON.parse(window.localStorage.getItem(WIDTHS_KEY)) || {};
    } catch (error) {
      return {};
    }
  }

  function storeWidth(name, width) {
    try {
      const widths = storedWidths();
      if (width === null) delete widths[name];
      else widths[name] = width;
      window.localStorage.setItem(WIDTHS_KEY, JSON.stringify(widths));
    } catch (error) {
      // Private window or blocked storage: the width still applies to this page.
    }
  }

  const wideLayout = () => !window.matchMedia("(max-width: 900px)").matches;
  const sidePanel = (ws, side) => $(side === "studio" ? ".panel--studio" : ".panel--sources", ws);
  // The variable in use now, and every variable a side's width sets (the first is stored).
  const widthVar = (ws, side) =>
    side === "studio" ? "--col-studio" : ws.classList.contains("is-reading") ? "--col-reader" : "--col-sources";
  const sideVars = (side) => (side === "studio" ? ["--col-studio"] : ["--col-sources", "--col-reader"]);

  function maxWidth(ws, side) {
    const other = sidePanel(ws, side === "studio" ? "sources" : "studio");
    return Math.max(SIDE_MIN, ws.clientWidth - (other ? other.offsetWidth : 0) - CHAT_MIN);
  }

  function describeHandle(ws, side, width, max) {
    const handle = $(`[data-resize='${side}']`, ws);
    if (!handle) return;
    handle.setAttribute("aria-valuemin", String(SIDE_MIN));
    handle.setAttribute("aria-valuemax", String(max));
    handle.setAttribute("aria-valuenow", String(Math.round(width)));
  }

  function setSideWidth(ws, side, wanted, remember) {
    const max = maxWidth(ws, side);
    const width = Math.round(Math.min(Math.max(wanted, SIDE_MIN), max));
    sideVars(side).forEach((name) => ws.style.setProperty(name, `${width}px`));
    if (remember) storeWidth(sideVars(side)[0], width);
    describeHandle(ws, side, width, max);
  }

  // Apply width changes without the column animation. The browser must compute the new
  // widths while "is-resizing" is still set; otherwise a style update after the class is
  // removed animates the change anyway (seen as a half-applied arrow-key step in CI).
  function withoutAnimation(ws, change) {
    ws.classList.add("is-resizing");
    change();
    void ws.offsetWidth; // flush styles now, with the animation off
    window.requestAnimationFrame(() => ws.classList.remove("is-resizing"));
  }

  // The width a panel is heading to: the set value, not the animated one mid-transition.
  function targetWidth(ws, side) {
    const set = parseFloat(ws.style.getPropertyValue(widthVar(ws, side)));
    return Number.isFinite(set) ? set : sidePanel(ws, side).offsetWidth;
  }

  // The stored widths, clamped for this window size without overwriting what was stored; the
  // defaults where nothing is stored. A width that only fitPanels set is dropped here.
  function applyStoredWidths() {
    const ws = workspace();
    if (!ws || !wideLayout()) return;
    const widths = storedWidths();
    withoutAnimation(ws, () => {
      for (const side of ["sources", "studio"]) {
        if (!sidePanel(ws, side)) continue;
        sideVars(side).forEach((name) => ws.style.removeProperty(name));
        const stored = widths[sideVars(side)[0]];
        if (typeof stored === "number") setSideWidth(ws, side, stored, false);
        else describeHandle(ws, side, sidePanel(ws, side).offsetWidth, maxWidth(ws, side));
      }
      fitPanels(ws);
    });
  }

  // Keep the chat at least CHAT_MIN wide after anything that changes the side columns: opening
  // or closing a source (without a set width the Sources column widens to read), a restored
  // width, or a narrower window. The Sources side gives way first, then Studio. Widths
  // set here are not stored, so the visitor's own choice comes back when there is room again.
  function fitPanels(ws) {
    if (!wideLayout()) return;
    const sources = sidePanel(ws, "sources");
    const studio = sidePanel(ws, "studio");
    if (!sources || !studio) return;
    const room = ws.clientWidth - CHAT_MIN;
    let left = sources.offsetWidth;
    let right = studio.offsetWidth;
    if (left + right <= room) return;
    if (!ws.classList.contains("sources-collapsed")) {
      left = Math.max(SIDE_MIN, room - right);
      ws.style.setProperty(widthVar(ws, "sources"), `${Math.round(left)}px`);
    }
    if (left + right > room && !ws.classList.contains("studio-collapsed")) {
      right = Math.max(SIDE_MIN, room - left);
      ws.style.setProperty("--col-studio", `${Math.round(right)}px`);
    }
  }

  document.addEventListener("pointerdown", (event) => {
    const handle = event.target.closest("[data-resize]");
    const ws = workspace();
    if (!handle || !ws || !wideLayout()) return;
    event.preventDefault();
    const side = handle.dataset.resize;
    handle.setPointerCapture(event.pointerId);
    ws.classList.add("is-resizing");
    handle.classList.add("is-dragging"); // only the edge being dragged lights up
    const move = (e) => {
      const box = ws.getBoundingClientRect();
      setSideWidth(ws, side, side === "studio" ? box.right - e.clientX : e.clientX - box.left, true);
    };
    const stop = () => {
      ws.classList.remove("is-resizing");
      handle.classList.remove("is-dragging");
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", stop);
      handle.removeEventListener("pointercancel", stop);
    };
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", stop);
    handle.addEventListener("pointercancel", stop);
  });

  document.addEventListener("keydown", (event) => {
    const handle = event.target.closest && event.target.closest("[data-resize]");
    const ws = workspace();
    if (!handle || !ws || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    const side = handle.dataset.resize;
    // The arrow moves the edge: right widens Sources, left widens Studio.
    const grow = (event.key === "ArrowRight") === (side === "sources") ? KEY_STEP : -KEY_STEP;
    withoutAnimation(ws, () => setSideWidth(ws, side, targetWidth(ws, side) + grow, true));
  });

  document.addEventListener("dblclick", (event) => {
    const handle = event.target.closest("[data-resize]");
    const ws = workspace();
    if (!handle || !ws) return;
    const side = handle.dataset.resize;
    // The default width may not leave the chat its room next to a widened other panel: re-fit.
    withoutAnimation(ws, () => {
      sideVars(side).forEach((name) => ws.style.removeProperty(name));
      storeWidth(sideVars(side)[0], null);
      fitPanels(ws);
    });
  });

  // Collapsible Sources and Studio panels on wide layouts, as in NotebookLM: more room for the
  // chat, or for a Studio output next to a passage. Each choice is kept per browser.
  const COLLAPSE_LABELS = { sources: "sources", studio: "Studio" };
  const collapseKey = (side) => `cc-${side}-collapsed`;

  function storedCollapsed(side) {
    try {
      return window.localStorage.getItem(collapseKey(side)) === "1";
    } catch (error) {
      return false;
    }
  }

  function setCollapsed(ws, side, collapsed, remember) {
    ws.classList.toggle(`${side}-collapsed`, collapsed);
    const button = $(`[data-collapse='${side}']`, ws);
    if (button) {
      const label = `${collapsed ? "Show" : "Hide"} ${COLLAPSE_LABELS[side]}`;
      button.setAttribute("aria-expanded", String(!collapsed));
      button.setAttribute("aria-label", label);
      button.title = label;
    }
    if (remember) {
      try {
        window.localStorage.setItem(collapseKey(side), collapsed ? "1" : "0");
      } catch (error) {
        // Private window or blocked storage: the choice still applies to this page.
      }
    }
  }

  function applyCollapsed() {
    const ws = workspace();
    if (!ws) return;
    for (const side of ["sources", "studio"]) {
      // An open source keeps Sources expanded.
      const reading = side === "sources" && ws.classList.contains("is-reading");
      const wanted = wideLayout() && storedCollapsed(side) && !reading;
      if (wanted !== ws.classList.contains(`${side}-collapsed`)) {
        withoutAnimation(ws, () => {
          setCollapsed(ws, side, wanted, false);
          fitPanels(ws);
        });
      }
    }
  }

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-collapse]");
    const ws = workspace();
    if (!button || !ws) return;
    const side = button.dataset.collapse;
    const collapse = !ws.classList.contains(`${side}-collapsed`);
    // Expanding brings back the panel's width, which may no longer leave the chat its room
    // (the other side may have been widened meanwhile): switch without the animation and re-fit.
    withoutAnimation(ws, () => {
      setCollapsed(ws, side, collapse, true);
      fitPanels(ws);
    });
  });

  let resizeTimer = 0;
  window.addEventListener("resize", () => {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(() => {
      applyStoredWidths();
      applyCollapsed();
    }, 150);
  });

  document.addEventListener("DOMContentLoaded", () => {
    applyStoredWidths();
    applyCollapsed();
    refreshFilter();
    restoreFilter();
    const box = $("#question");
    if (box) updateCounter(box);
    scrollChat();
  });
})();
