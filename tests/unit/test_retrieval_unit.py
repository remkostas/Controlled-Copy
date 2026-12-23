"""FR-RET-01: rank fusion."""

import pytest

from controlled_copy.retrieval.search import RRF_K, extract_identifiers, fts_query, rrf, select_top

pytestmark = [pytest.mark.unit, pytest.mark.stage1]


def test_tc_ret_001_fused_order_matches_reciprocal_rank_formula():
    fts = [10, 20, 30]
    vec = [30, 40, 10]
    fused = dict(rrf([fts, vec]))
    assert fused[10] == pytest.approx(1 / (RRF_K + 1) + 1 / (RRF_K + 3))
    assert fused[30] == pytest.approx(1 / (RRF_K + 3) + 1 / (RRF_K + 1))
    assert fused[20] == pytest.approx(1 / (RRF_K + 2))
    assert fused[40] == pytest.approx(1 / (RRF_K + 2))
    order = [item for item, _ in rrf([fts, vec])]
    assert order[:2] == [10, 30]  # tie broken by ID, deterministic
    assert set(order) == {10, 20, 30, 40}


def test_tc_ret_004_the_best_hits_of_each_search_are_added():
    both = [11, 12, 13, 14, 15, 16, 17]
    only_vector = [1, 2, *both]
    fused = rrf([both, only_vector])
    assert 1 not in [item for item, _ in fused[:6]], "plain fusion drops it"
    chosen = select_top([both, only_vector], 6)
    assert set(fused[:6]) < set(chosen), "nothing that was found before is lost"
    assert {item for item, _ in chosen} - {item for item, _ in fused[:6]} == {1, 2}
    assert chosen == [pair for pair in fused if pair in chosen], "fused order"
    assert select_top([both, both], 6) == rrf([both, both])[:6], "usually nothing is added"
    assert [item for item, _ in select_top([[5, 7], [6, 5]], 1)] == [5, 6]


def test_tc_ret_001_fts_query_is_quoted_and_safe():
    import sqlite3

    query = fts_query('What does GR-204 mean? "DROP" AND NEAR(x) * col:value')
    assert '"gr 204"' in query
    assert '"drop"' in query
    assert all(t.startswith('"') and t.endswith('"') and t.count('"') == 2 for t in query.split(" OR "))
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE VIRTUAL TABLE t USING fts5(body, tokenize = 'porter unicode61')")
    conn.execute("INSERT INTO t VALUES ('error GR-204 means the quantity is too high')")
    assert conn.execute("SELECT count(*) FROM t WHERE t MATCH ?", (query,)).fetchone()[0] == 1


def test_tc_ret_001_identifiers_are_extracted():
    assert extract_identifiers("Error GR-204 and SOP-INB-001, not 2026") == ["GR-204", "SOP-INB-001"]


def test_tc_ret_005_codes_without_their_hyphen_are_recognised():
    """Issue #61: people type GR299."""
    for typed in ("GR299 what to do?", "GR 299 what to do?", "gr-299 what to do?", "the screen says gr299"):
        assert extract_identifiers(typed) == ["GR-299"], typed
        assert '"gr 299"' in fts_query(typed), typed
    assert extract_identifiers("wait in 10 minutes, bay 12, serial AB12CD34, order X-GR299") == []
    assert extract_identifiers("GR204, then SOP-INB-001") == ["GR-204", "SOP-INB-001"], "in order"
