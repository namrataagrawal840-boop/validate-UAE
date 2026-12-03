"""Trust breakdown, the app changelog in version history, and the beginner deck."""
import copy

import pytest

from app import trust as T, history as H, methods as M, report_export as RX, market_size as MZ
from app.compute import compute
from tests.test_funnel import state


@pytest.fixture(scope="module")
def res():
    s = state("kitchen"); return s, compute(s)


def test_shares_add_up_and_founder_numbers_count_as_estimates(res):
    s, r = res
    b = T.breakdown(r)
    assert abs(sum(b["shares"].values()) - 1) < 1e-9 and b["level"] in ("Low", "Medium", "High")
    r2 = copy.deepcopy(r)
    for k in ("fixed", "price", "setup", "cac", "churn", "var_pct", "capacity"): r2["assumptions"][k]["label"] = "measured"
    b2 = T.breakdown(r2)
    assert b2["shares"]["checked"] > b["shares"]["checked"] and b2["solid"] > b["solid"]


def test_every_item_has_a_source_and_a_way_to_check(res):
    s, r = res
    its = T.items(r, MZ.size(r), s)
    assert all(x["source"] and x["check"] for x in its)
    assert any(x["kind"] == "official" and x["url"].startswith("https://") for x in its)
    assert T.test_count() >= 100


def test_history_explains_app_updates(res):
    s, r = res
    new = H.summary(r, s); old = dict(new, model="2026.10")
    ch = H.diff(new, old)["changes"]
    assert "12.06 million" in M.CHANGELOG[1]["changes"][0] and any("App updated to version 2026.11.2" in x for x in ch)
    assert not any("App updated" in x for x in H.diff(new, dict(new))["changes"])


def test_beginner_deck_has_answers_trust_and_glossary(res):
    s, r = res
    c = RX.content(r, s, MZ.size(r), [], [], "Kitchen", "me")
    assert c["meaning"] and c["glossary"] and c["trust"]["level"]
    from pptx import Presentation
    import io
    prs = Presentation(io.BytesIO(RX.slides(c)))
    texts = [" ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame) for sl in prs.slides]
    assert len(texts) == 11 and texts[1].count("Our answer") == 1 and "Trust level" in texts[7] and "What the terms mean" in texts[10]
    assert all("What this means for you" in t for t in texts[1:8])
