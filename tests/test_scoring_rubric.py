"""The rubric model. All companies are FICTIONAL, except the Larvotto check, which
uses the public December 2024 facts listed in research/group_criteria.md."""
import json
import copy
from datetime import date

import pytest

import mock_ai as m
from cmm import scoring, store
from cmm.config import load_config
from cmm.extract_schema import COMMODITY_TERMS
from cmm.fit import why_it_fits

CFG = load_config()
RUB = CFG["rubric"]
TODAY = date(2026, 12, 29)
LEVELS = ["search_summary", "news_article", "full_document", "register_filing"]


@pytest.fixture
def con(tmp_path):
    c = m.database(tmp_path)
    store.upsert_entity(c, id="zorb", legal_name="Zorblax Testowa S.A.", country="PL", identity_status="confirmed",
                        source_url="https://example.invalid/r", checked_at="2026-12-28")
    return c


def claim(con, ref, field="context", *, entity="zorb", level="full_document", label=None, **kw):
    label = label or ("unverified" if level == "search_summary" else "stated")
    return store.save_claim(con, {
        "origin": "curated", "status": "accepted", "assertion": "asserted", "evidence_ref": ref, "entity_id": entity, "field": field,
        "evidence_level": level, "label": label, "statement": f"Statement {ref}.", "source_name": f"Source {ref}",
        "source_url": f"https://example.invalid/{ref}", "accessed_date": "2026-12-28", "published_date": "2026-12-01",
        **dict.fromkeys(("date_start", "date_end", "counterparty_name", "commodity", "event_key"), ""), **kw})


def opp(con, id="o1", inputs=None, businesses=("trading",), entity="zorb", country="PL", **kw):
    store.upsert_opportunity(con, id=id, entity_id=entity, title=f"Opportunity {id}", country=country, businesses=list(businesses),
                             inputs={k: {"value": v[0], "evidence": list(v[1:])} for k, v in (inputs or {}).items()}, **kw)


def score(con, id="o1", cfg=CFG, **kw):
    return scoring.score_opportunity(con, id, cfg, today=kw.pop("today", TODAY), **kw)


def biz(s, name):
    return next(b for b in s.businesses if b.business == name)


def crit(s, name, key):
    return next(c for c in biz(s, name).criteria if c.key == key)


def gate(s, key, name="trading"):
    return next((g for g in biz(s, name).gates if g.key == key), None)


# ---------------------------------------------------------------- hand-worked scores
def test_larvotto_december_2024(con):
    """group_criteria.md gives 88 by adding its own points. Here, all evidence is a filing (factor 1.0):
      commodity 20 x 20/20 (antimony)                                   = 20
      actionability 20 x (20 free + 20 stated need) / 40                = 20
      deal size 15 x 15/15 (US$4.0m)                                    = 15
      edge 15 x (10 senior + 0 not known) / 20                          = 7.5, high 15 (no market rating for Australia)
      time 10 x (10 PFS on a former mine + 8 for 22 months) / 25        = 7.2
      crowding: no rating for Australia                                 = 0, high 10
      risk 10 x (0 no co-funding + 5 Australia) / 10                    = 5
    Low 74.7, high 92.2. The 88 lies inside. It is above our low because the memo has no criterion for the
    market around the deal, which we do not know, and gives security and stage a larger share."""
    store.upsert_entity(con, id="larvotto", legal_name="Larvotto Resources Limited", country="AU", identity_status="confirmed")
    reg = dict(entity="larvotto", level="register_filing", published_date="2024-12-11", accessed_date="2026-12-28")
    for ref in ("sb", "free", "ticket", "stage", "time", "charge", "country", "nogrant"):
        claim(con, ref, **reg)
    claim(con, "raise", "financing_need", **reg)
    opp(con, entity="larvotto", country="AU", businesses=["xcelsior"], inputs={
        "commodity": ("antimony", "sb"), "offtake_status": ("free", "free"), "funding_need_usd_m": (4.0, "ticket"),
        "stage": ("pfs_past_producer", "stage"), "months_to_first_sale": (22, "time"), "security_available": ("senior", "charge"),
        "cofunding": ("none", "nogrant"), "country": ("AU", "country")})
    s = score(con, today=date(2024, 12, 31))
    assert [c.low for c in biz(s, "xcelsior").criteria] == [20, 20, 15, 7.5, 7.2, 0, 5]
    assert (s.low, s.high, s.best_business) == (74.7, 92.2, "xcelsior")
    assert s.low < 88 < s.high and biz(s, "xcelsior").band == "Approach now"
    # Two years later the same December 2024 evidence of a need is history.
    assert score(con).low < s.low and any("raise" in h for h in score(con).history)


def test_a_trading_score_by_hand(con):
    """chrome 25/25 x 0.7 x 20 = 14. Buys chromite: 20/40 x 0.7 x 20 = 7, need not known (+10 high).
    Crowding 4 of 5: share 0.25 x min(0.45, 0.7) x 10 = 1.1. Edge: 10/20 x 0.5 x 0.45 x 15 = 1.7 (structure +7.5 high).
    Deal size, time and risk not known: +35 high."""
    claim(con, "uses", "buys_target_commodity", level="news_article", commodity="chrome")
    opp(con, inputs={"commodity": ("chromite sand", "uses")})
    s = score(con)
    assert [c.low for c in biz(s, "trading").criteria] == pytest.approx([14, 7, 0, 1.6875, 0, 1.125, 0], abs=0.01)
    assert s.low == 23.8 and s.high == round(23.8 + 10 + 15 + 7.5 + 10 + 10, 1)


# ---------------------------------------------------------------- evidence and unknowns
@pytest.mark.parametrize("label,level,factor", [
    ("stated", "register_filing", 1.0), ("stated", "full_document", 0.9), ("stated", "news_article", 0.7),
    ("unverified", "search_summary", 0.25), ("inferred", "register_filing", 0.5), ("inferred", "news_article", 0.35),
    ("unverified", "full_document", 0.25)])
def test_evidence_factor(label, level, factor):
    assert scoring.evidence_factor({"label": label, "evidence_level": level}, CFG) == pytest.approx(factor)


def test_better_evidence_never_lowers_a_score(con):
    opp(con, businesses=["trading", "xcelsior"], inputs={
        "commodity": ("chrome", "a"), "offtake_status": ("free", "b"), "position_usd_m": (3, "c"), "funding_need_usd_m": (3, "c"),
        "months_to_first_sale": (5, "b"), "stated_need": ("yes", "b"), "cofunding": ("awarded", "d")})
    for ref in "abcd":
        last = -1.0
        for other in "abcd":
            claim(con, other, level="news_article")
        for level in LEVELS:
            claim(con, ref, level=level)
            s = score(con)
            now = biz(s, "trading").low + biz(s, "xcelsior").low
            assert now >= last
            last = now
    before = score(con).low
    claim(con, "extra", "seeking_offtake", level="search_summary")              # one more weak source
    assert score(con).low >= before


def test_no_and_not_known_never_look_the_same(con):
    claim(con, "x", level="register_filing")
    opp(con, "no", {"offtake_status": ("committed", "x"), "cofunding": ("none", "x")}, ["xcelsior"])
    opp(con, "unknown", {"offtake_status": (None,), "cofunding": ("unknown", "x")}, ["xcelsior"])
    no, unknown = score(con, "no"), score(con, "unknown")
    a, b = crit(no, "xcelsior", "risk"), crit(unknown, "xcelsior", "risk")
    assert (a.known, a.low, a.high) == (True, 0, 5) and (b.known, b.low, b.high) == (False, 0, 10)
    assert "so no points" in a.reason and "not known" in b.reason
    assert "not known" in crit(unknown, "xcelsior", "actionability").reason
    assert "Is the output free to sell?" in unknown.unknowns and "Is the output free to sell?" not in no.unknowns


def test_only_accepted_and_asserted_claims_earn_points(con):
    opp(con, inputs={"position_usd_m": (3, "p"), "route": ("workable", "r")})
    for status in ("review", "rejected", "superseded"):
        claim(con, "p", status=status)
        assert crit(score(con), "trading", "deal_size").low == 0
    for assertion in ("negated", "planned", "conditional", "ended", "reported_by_others"):
        claim(con, "p", assertion=assertion)
        c = crit(score(con), "trading", "deal_size")
        assert (c.low, c.high, c.known) == (0, 15, False)
    claim(con, "p")
    assert crit(score(con), "trading", "deal_size").low == 13.5
    assert crit(score(con), "trading", "risk").low == 0                # evidence "r" does not exist
    claim(con, "n", "seeking_offtake", assertion="negated")
    assert "there is none" in crit(score(con), "trading", "actionability").reason


def test_an_unknown_material_is_reported_not_scored_as_zero(con):
    claim(con, "a")
    opp(con, inputs={"commodity": ("unobtainium", "a")})
    s = score(con)
    c = crit(s, "trading", "commodity_fit")
    assert (c.known, c.high) == (False, 20) and any("unobtainium" in f for f in s.flags)


def test_every_material_the_extractor_knows_has_a_family():
    assert [k for k in COMMODITY_TERMS if not scoring.families_of([k], RUB)[0]] == []
    names = [n for ns in RUB["families"].values() for n in ns]
    assert len(names) == len(set(names))
    used = {f for t in RUB["commodity_tables"].values() for tier in t for f in tier["families"]}
    assert used <= set(RUB["families"])


def test_a_purchase_of_another_material_does_not_count(con):
    claim(con, "mg", "buys_target_commodity", commodity="magnesium")
    claim(con, "cr")
    opp(con, inputs={"commodity": ("chromite", "cr")})
    assert crit(score(con), "trading", "actionability").low == 0


# ---------------------------------------------------------------- events, expiry, conflicts
def test_one_event_scores_once(con):
    for i in range(3):
        claim(con, f"copy{i}", "seeking_offtake", event_key="zorb-announcement", level="news_article")
    opp(con, inputs={"trading_product": ("regular", "copy0")})
    c = crit(score(con), "trading", "actionability")
    assert c.low == 7 and c.high == 17 and "already counts under" in c.reason
    claim(con, "other", level="news_article")
    opp(con, inputs={"trading_product": ("regular", "other")})
    assert crit(score(con), "trading", "actionability").low == 14


def test_an_event_is_used_where_it_is_worth_most(con):
    claim(con, "e", event_key="one", level="register_filing")
    opp(con, inputs={"trading_product": ("one_off", "e"), "months_to_first_sale": (3, "e")})
    s = score(con)                                            # 20 x 8/40 = 4 against 10 x 15/15 = 10
    assert crit(s, "trading", "time_to_revenue").low == 10 and crit(s, "trading", "actionability").low == 0


def test_signals_expire_by_type_and_become_history(con):
    opp(con, businesses=["xcelsior"])
    claim(con, "r", "raising_capital", published_date="2026-08-01")
    assert crit(score(con), "xcelsior", "actionability").low == 9
    claim(con, "r", "raising_capital", published_date="2026-05-01")
    s = score(con)
    assert crit(s, "xcelsior", "actionability").low == 0 and "out of date" in crit(s, "xcelsior", "actionability").reason
    assert len(s.history) == 1 and "Statement r" in s.history[0]
    claim(con, "r", "raising_capital", published_date="2026-12-01", date_start="2025-01-10", date_end="2025-01-10")
    assert score(con).history                                 # a new article about an old event
    claim(con, "r", "grant_received", published_date="2025-08-01")
    assert crit(score(con), "xcelsior", "risk").low == 4.5
    claim(con, "r", "grant_received", published_date="")
    assert "no date" in crit(score(con), "xcelsior", "risk").reason


def test_loans_from_public_banks_count_as_money_alongside(con):
    opp(con, businesses=["xcelsior"])
    claim(con, "r", "development_bank_funding", level="register_filing")
    assert crit(score(con), "xcelsior", "risk").low == 5


def test_stated_beats_inferred_newer_beats_older_else_a_person_decides(con):
    opp(con)
    claim(con, "yes", "seeking_offtake", level="news_article")
    claim(con, "no", "seeking_offtake", assertion="negated", label="inferred", level="register_filing")
    s = score(con)
    assert crit(s, "trading", "actionability").low == 7 and gate(s, "conflict") is None
    claim(con, "no", "seeking_offtake", assertion="negated", level="news_article")
    s = score(con)
    assert gate(s, "conflict").outcome == "hold" and not s.main_list
    assert crit(s, "trading", "actionability").low == 0 and "sources disagree" in crit(s, "trading", "actionability").reason
    claim(con, "yes", "seeking_offtake", level="news_article", published_date="2026-02-01")
    s = score(con)
    assert gate(s, "conflict") is None and "there is none" in crit(s, "trading", "actionability").reason


def test_two_figures_for_one_event_are_a_conflict(con):
    opp(con, businesses=["xcelsior"])
    claim(con, "a", "grant_received", date_start="2026-06-01", value_num=5e6, value_currency="PLN")
    claim(con, "b", "grant_received", date_start="2026-06-01", value_num=9e6, value_currency="PLN")
    assert gate(score(con), "conflict", "xcelsior")
    claim(con, "b", "grant_received", date_start="2026-06-01", value_num=5.1e6, value_currency="PLN")
    assert not gate(score(con), "conflict", "xcelsior")


# ---------------------------------------------------------------- gates
def test_identity_and_a_read_document_are_needed_for_the_main_list(con):
    claim(con, "a", level="search_summary")
    opp(con, inputs={"commodity": ("chrome", "a")})
    s = score(con)
    assert not s.main_list and [g.outcome for g in biz(s, "trading").gates][:2] == ["pass", "hold"]
    claim(con, "land", "country", value_normalised="PL", level="register_filing")
    assert not score(con).main_list                           # a register entry about the address is not enough
    claim(con, "a")
    assert "No full document" not in " ".join(score(con).held_because)
    claim(con, "a", "buys_target_commodity")                  # the main list also needs a stated reason
    assert score(con).main_list
    store.upsert_entity(con, id="new", legal_name="Newco Fikcja", identity_status="unverified")
    claim(con, "n", entity="new")
    opp(con, "o2", {"commodity": ("chrome", "n")}, entity="new")
    s = score(con, "o2")
    assert not s.main_list and s.low > 0 and "Newco Fikcja has no confirmed register number" in s.held_because[0]


def test_insolvency_and_sanctions_stop(con):
    claim(con, "a", level="register_filing")
    opp(con, inputs={"commodity": ("chrome", "a")})
    claim(con, "i", "insolvency_or_restructuring", level="register_filing", statement="A court declared Zorblax bankrupt.")
    s = score(con)
    assert s.low == s.high == 0 and gate(s, "insolvency").outcome == "stop" and not s.main_list
    for change in ({"assertion": "conditional"}, {"level": "search_summary"}, {"published_date": "2020-01-01"}):
        claim(con, "i", "insolvency_or_restructuring", **{"level": "news_article", "statement": "A court declared Zorblax bankrupt.", **change})
        s = score(con)
        assert gate(s, "insolvency").outcome == "hold" and s.low > 0 and not s.main_list
    claim(con, "i", "insolvency_or_restructuring", assertion="ended")
    assert gate(score(con), "insolvency").outcome == "pass"
    assert "Not checked" in gate(score(con), "sanctions").reason
    opp(con, inputs={"commodity": ("chrome", "a"), "sanctions_finding": ("open", "a")})
    assert score(con).low == 0 and gate(score(con), "sanctions").outcome == "stop"


def strong(con, id="o1", **kw):
    """Scores above every cap for trading."""
    for r in ("a", "b", "c", "d", "e", "f"):
        claim(con, r, "seeking_offtake" if r == "c" else "context", level="register_filing")       # the need is stated
    opp(con, id, {"commodity": ("chrome", "a"), "trading_product": ("regular", "b"), "stated_need": ("yes", "c"), "position_usd_m": (3, "d"),
                  "months_to_first_sale": (3, "e"), "structure": ("exclusive_marketing", "f"), "route": ("workable", "a"),
                  "assay_seen": ("yes", "a"), **kw.pop("inputs", {})}, **kw)


def test_a_trading_partner_caps_but_stays_visible(con):
    strong(con)
    free = score(con)
    assert free.low > 80 and free.main_list
    claim(con, "p", "existing_trading_partner", counterparty_name="Wogen Resources Ltd")
    s = score(con)
    assert s.low == s.high == 50 and s.main_list and "Wogen Resources Ltd" in gate(s, "trading_partner").reason
    assert any("Wogen Resources Ltd" in f and "Check with colleagues" in f for f in s.flags)
    claim(con, "p", "existing_trading_partner", counterparty_name="Glencore plc")
    assert any("trader or competitor" in f for f in score(con).flags)
    claim(con, "p", "existing_trading_partner", counterparty_name="Wogentron Fikcja")
    assert not any("Wogentron" in f for f in score(con).flags)             # a similar name is not a match
    claim(con, "p", "existing_trading_partner")
    assert any("does not name the other side" in f for f in score(con).flags)
    claim(con, "p", "existing_trading_partner", level="search_summary")
    s = score(con)
    assert s.low == 50 and s.high == free.high                             # weak evidence caps the low score only


def test_a_buyers_own_sales_contract_does_not_cap_it(con):
    strong(con, inputs={"role": ("buyer", "a")})
    claim(con, "p", "offtake_signed", counterparty_name="Someone")
    assert score(con).low > 80
    strong(con, inputs={"role": ("producer", "a")})
    assert score(con).low == 50


def test_deal_breakers_from_the_criteria_memo(con):
    strong(con, inputs={"captive_supply": ("yes", "a")})
    assert score(con).low == 30 and gate(score(con), "T-X3").cap == 30
    strong(con, inputs={"captive_supply": (True, "a")})
    assert score(con).low == 30
    claim(con, "mine")
    opp(con, "coal", {"commodity": ("coal", "mine")}, ["xcelsior"])
    assert gate(score(con, "coal"), "X-X4", "xcelsior").outcome == "stop"
    opp(con, "heap", {"target_mineral": ("chromite", "mine"), "mineral_class": ("metal_slag", "mine")}, ["finetech"])
    assert score(con, "heap").high == 0


def test_finetech_needs_measured_data_and_rules_have_edges(con):
    claim(con, "a", level="register_filing")
    opp(con, inputs={"target_mineral": ("chromite", "a"), "feed_grade_pct": (20, "a")}, businesses=["finetech"])
    assert gate(score(con), "F-0", "finetech").cap == 50
    s = scoring.Scorer(con, store.get_opportunity(con, "o1"), CFG, TODAY)
    f2 = RUB["businesses"]["finetech"]["criteria"]["risk"][0]
    read = s._reader(f2["from"][0], 20)
    assert [read(v)[0] for v in (9, 10, 106, 107, 250, 251)] == [0, 1, 1, 0.25, 0.25, 0]
    x3 = RUB["businesses"]["xcelsior"]["criteria"]["deal_size"][0]
    read = s._reader(x3["from"][0], 15)
    assert [round(read(v)[0] * 15) for v in (0.9, 1, 1.9, 2, 8, 8.1, 15, 16, 25, 26)] == [0, 8, 8, 15, 15, 10, 10, 4, 4, 0]
    assert read(9)[2] and read("4 million") is None


# ---------------------------------------------------------------- final check
def verdict(monkeypatch, **kw):
    v = {"verdict": "downgrade", "problems": [{"code": "x", "text": "the case rests on one weak source", "claim_ids": [], "words": ""}],
         "score_factor": 0.75, "hold": False, "up_to_date": True, "model": "m", "created_at": "2026-12-29T00:00:00", **kw}
    monkeypatch.setattr(scoring, "_final_check", lambda *a: v)


def test_the_final_check_can_only_lower(con, monkeypatch):
    strong(con)
    free = score(con)
    assert gate(free, "final_check") is None
    verdict(monkeypatch)
    s = score(con)
    assert s.low == pytest.approx(free.low * 0.75, abs=0.1) and "one weak source" in gate(s, "final_check").reason
    verdict(monkeypatch, score_factor=1.6, verdict="confirm")
    assert score(con).low == free.low
    verdict(monkeypatch, up_to_date=False, hold=True)                   # a flag stands until it is checked again; the score is untouched
    s = score(con)
    assert gate(s, "final_check").outcome == "hold" and s.low == free.low and not s.main_list
    verdict(monkeypatch, up_to_date=False)                              # an old downgrade has no effect
    s = score(con)
    assert gate(s, "final_check").outcome == "not_checked" and s.low == free.low and s.main_list
    assert "no effect" in gate(s, "final_check").reason and any("Final check" in u for u in s.unknowns)          # never shown as passed
    verdict(monkeypatch, verdict="flag", hold=True, score_factor=0.5)
    assert not score(con).main_list


# ---------------------------------------------------------------- weights, ranking, flags
def test_slider_weights_do_not_touch_the_config(con):
    strong(con)
    before = copy.deepcopy(CFG["rubric"])
    s = score(con, weights={"commodity_fit": 80, "deal_size": 0})
    assert crit(s, "trading", "deal_size").weight == 0 and crit(s, "trading", "commodity_fit").weight == pytest.approx(80 / 145 * 100, abs=0.01)
    assert sum(c.weight for c in biz(s, "trading").criteria) == pytest.approx(100, abs=0.05)
    assert CFG["rubric"] == before
    for bad in ({"colour": 5}, {"deal_size": -1}, {"deal_size": float("nan")}, dict.fromkeys(RUB["criteria"], 0)):
        with pytest.raises(ValueError):
            scoring.rubric_weights(CFG, bad)


def test_ranks_and_their_range_are_repeatable(con):
    strong(con, "best")
    claim(con, "weak1", level="news_article")
    opp(con, "commodity-only", {"commodity": ("chrome", "weak1")})
    opp(con, "size-only", {"position_usd_m": (3, "weak1"), "route": ("workable", "weak1")})
    a, b = (scoring.score_opportunities(con, CFG, today=TODAY) for _ in range(2))
    assert [s.to_dict() for s in a] == [s.to_dict() for s in b]
    assert [s.rank for s in a] == [1, 2, 3] and a[0].opportunity_id == "best" and a[0].rank_low == a[0].rank_high == 1
    assert all(s.rank_low <= s.rank <= s.rank_high for s in a) and a[2].rank_low == 2 and a[1].rank_high == 3
    assert scoring.score_opportunity(con, "size-only", CFG, today=TODAY).rank == next(s.rank for s in a if s.opportunity_id == "size-only")


def test_larvotto_pattern_needs_both_sides(con):
    extra = {"offtake_status": ("free", "b"), "funding_need_usd_m": (3, "d"), "stage": ("restart", "e"), "security_available": ("senior", "f"),
             "cofunding": ("awarded", "d"), "country": ("PL", "a")}
    strong(con, businesses=["trading", "xcelsior"], inputs=extra)
    s = score(con)
    assert min(biz(s, "trading").low, biz(s, "xcelsior").low) >= 60 and any("Larvotto pattern" in f for f in s.flags)
    strong(con)
    assert not any("Larvotto" in f for f in score(con).flags)


def test_only_listed_businesses_can_be_the_headline(con):
    claim(con, "a", level="register_filing")
    opp(con, inputs={"commodity": ("tin", "a")}, businesses=["trading"])
    s = score(con)
    assert biz(s, "xcelsior").low > biz(s, "trading").low and s.best_business == "trading"
    assert biz(s, "xcelsior").band == RUB["not_proposed_label"]


def test_rejected_leads_flag_similar_weak_ones_without_a_cut(con):
    claim(con, "s1", level="search_summary")
    claim(con, "s2", level="register_filing")
    opp(con, "bad", {"commodity": ("chrome", "s1")})
    opp(con, "like", {"commodity": ("chromite sand", "s1")})
    opp(con, "other", {"target_mineral": ("cassiterite", "s2")}, ["finetech"])
    before = score(con, "like").low
    store.set_pipeline_status(con, "bad", "Rejected", reason="Evidence too thin")
    s = score(con, "like")
    assert s.low == before
    flag = next(f for f in s.flags if "rejected" in f)
    assert "Evidence too thin" in flag and "weak evidence" in flag and "chrome" in flag and "not changed" in flag
    assert not any("rejected" in f for f in score(con, "other").flags)
    assert not score(con, "bad").main_list and not any("Similar" in f for f in score(con, "bad").flags)


def test_not_recommended_is_kept_off_the_main_list(con):
    strong(con, not_recommended="No market")
    s = score(con)
    assert not s.main_list and "No market" in s.held_because[-1]


# ---------------------------------------------------------------- why it fits
def test_the_paragraph_names_its_evidence_and_the_reason_against(con):
    claim(con, "uses", "buys_target_commodity", level="news_article", commodity="chrome", statement="Zorblax buys chromite sand.")
    opp(con, inputs={"commodity": ("chromite sand", "uses")})
    text = score(con).why_it_fits
    assert text.startswith("Zorblax buys chromite sand (Source uses, published 2026-12-01; news article read).")
    assert "https://acruxresources.co.za/acrux-trading/" in text
    assert "The need is not stated: no source we read says that the company is looking for a new supplier or buyer. Still" in text
    assert "The strongest reason against: " in text and "—" not in text
    claim(con, "uses", "buys_target_commodity", label="inferred", commodity="chrome", statement="Zorblax may use chromite.")
    assert "our inference, not stated by the source" in score(con).why_it_fits
    claim(con, "want", "seeking_feedstock", statement="Zorblax seeks a chromite supplier.")
    assert "Zorblax seeks a chromite supplier (" in score(con).why_it_fits and "not stated" not in score(con).why_it_fits.replace("not stated by the source", "") and score(con).why_it_fits.startswith("Zorblax seeks")
    claim(con, "p", "existing_trading_partner", counterparty_name="Glencore")
    assert "strongest reason against: A trading partner is already in place: Glencore" in score(con).why_it_fits


def test_the_paragraph_uses_accepted_claims_only(con):
    claim(con, "a", status="review", statement="Secret claim.")
    opp(con, inputs={"commodity": ("chrome", "a")}, evidence_refs=["a"])
    assert "Secret" not in score(con).why_it_fits and "No accepted evidence" in score(con).why_it_fits
    o = store.get_opportunity(con, "o1")
    assert "Secret" not in why_it_fits(o, store.list_claims(con, status=None), CFG)
    claim(con, "a", statement="Open claim.")
    assert why_it_fits(o, store.list_claims(con), CFG).startswith("Open claim (")


def test_the_paragraph_never_puts_our_words_on_the_groups_list(con):
    """Acrux lists chrome ore, not chromite sand."""
    claim(con, "a")
    opp(con, inputs={"commodity": ("chromite sand", "a")})
    assert "own list of commodities includes chrome ore (" in score(con).why_it_fits


def test_the_curator_can_name_the_main_risk(con):
    claim(con, "a")
    claim(con, "r", statement="The state is holding back a grant.")
    opp(con, inputs={"commodity": ("chrome", "a"), "main_risk": ("yes", "r")})
    s = score(con)
    assert "strongest reason against: The state is holding back a grant (Source r" in s.why_it_fits
    claim(con, "r", status="review", statement="The state is holding back a grant.")
    assert "holding back" not in score(con).why_it_fits and score(con).low == s.low


# ---------------------------------------------------------------- lessons from the first run on real data
def test_evidence_about_another_material_does_not_count(con):
    claim(con, "bricks", "commodity_purchased", commodity="refractories")
    claim(con, "coal", commodity="coal")
    claim(con, "cr")
    opp(con, inputs={"commodity": ("ferrochrome", "cr"), "trading_product": ("regular", "coal")})
    c = crit(score(con), "trading", "actionability")
    assert c.low == 0 and "another material (coal)" in c.reason


def test_an_operating_plant_earns_stage_points_only_with_a_need(con):
    claim(con, "op")
    opp(con, inputs={"stage": ("operating", "op")}, businesses=["xcelsior"])
    c = crit(score(con), "xcelsior", "time_to_revenue")
    assert (c.known, c.low, c.high) == (False, 0, 10) and "needs money" in c.reason
    claim(con, "need", "financing_need")
    assert crit(score(con), "xcelsior", "time_to_revenue").low == 5.4


def test_a_buyers_sales_agent_matters_to_a_lender_only(con):
    strong(con, businesses=["trading", "xcelsior"], inputs={"role": ("buyer", "a"), "commodity": ("ferrochrome", "a")})
    claim(con, "p", "existing_trading_partner", commodity="ferrosilicon", counterparty_name="Sister")
    s = score(con)
    assert gate(s, "trading_partner").outcome == "not_checked" and gate(s, "trading_partner", "xcelsior").outcome == "cap"


def test_not_recommended_is_not_ranked_and_inference_is_flagged(con):
    claim(con, "a", level="register_filing")
    claim(con, "i", label="inferred")
    opp(con, "good", {"commodity": ("chrome", "i")})
    opp(con, "advised-against", {"commodity": ("chrome", "a")}, not_recommended="There is no market.")
    rows = scoring.score_opportunities(con, CFG, today=TODAY)
    assert [(s.opportunity_id, s.rank, s.rank_high) for s in rows] == [("good", 1, 1), ("advised-against", 0, 0)]
    assert rows[0].low < rows[1].low
    assert "We advise against this. There is no market." in rows[1].why_it_fits
    assert any("own inference" in f for f in rows[0].flags) and "rests on our own inference" in rows[0].why_it_fits


# ---------------------------------------------------------------- linked companies
def company(con, id, name, **kw):
    store.upsert_entity(con, id=id, legal_name=name, **{"country": "PL", "identity_status": "confirmed", **kw})


def test_another_companys_insolvency_is_not_a_risk_of_this_lead(con):
    company(con, "rival", "Rivalex S.A.")
    claim(con, "r", "insolvency_or_restructuring", entity="rival", level="register_filing", statement="A court declared Rivalex bankrupt.")
    strong(con, evidence_refs=["r"])                         # cited, but there is no recorded link
    s = score(con)
    assert s.main_list and gate(s, "linked_insolvency") is None and gate(s, "insolvency").outcome == "not_checked"
    assert "Rivalex" not in " ".join([s.why_it_fits, *s.flags, *s.linked_facts, *(g.reason for g in biz(s, "trading").gates)])
    store.link_entities(con, "holding", "zorb", "parent_of")
    store.link_entities(con, "holding", "rival", "parent_of")
    assert gate(score(con), "linked_insolvency") is None     # a sister company is not a link either
    store.link_entities(con, "rival", "zorb", "partner_of")
    s = score(con)
    g = gate(s, "linked_insolvency")
    assert g.outcome == "hold" and g.reason.startswith("Rivalex S.A., its partner or host: bankruptcy or liquidation.")
    assert s.low > 0 and not s.main_list and gate(s, "insolvency").outcome == "not_checked"


@pytest.mark.parametrize("statement,own,linked", [
    ("A court declared the company bankrupt.", "stop", "hold"),
    ("A court opened restructuring proceedings.", "stop", "hold"),
    ("The company signed debt papers with its lenders. They put off final repayment to 2030.", "hold", "pass"),
    ("The company is in difficulty.", "hold", "hold"),
    ("Lenders put off repayment to avoid insolvency.", "hold", "hold")])
def test_kinds_of_financial_trouble(con, statement, own, linked):
    company(con, "host", "Hostex S.A.")
    store.link_entities(con, "host", "zorb", "partner_of")
    strong(con)
    claim(con, "t", "insolvency_or_restructuring", entity="host", level="register_filing", statement=statement)
    s = score(con)
    assert gate(s, "linked_insolvency").outcome == linked and s.low > 0 and "Hostex S.A." in gate(s, "linked_insolvency").reason
    if "put off final" in statement:
        assert "not insolvency" in gate(s, "linked_insolvency").reason and s.main_list
    claim(con, "t", "insolvency_or_restructuring", level="register_filing", statement=statement)
    s = score(con)
    assert gate(s, "insolvency").outcome == own and gate(s, "insolvency").reason.startswith("Zorblax Testowa S.A.")


def test_a_project_is_identified_through_the_company_that_runs_it(con):
    company(con, "plant", "Zorb smelter project", kind="project", identity_status="unverified")
    claim(con, "a", entity="plant", level="register_filing")
    opp(con, inputs={"commodity": ("chrome", "a")}, entity="plant")
    g = gate(score(con), "identity_confirmed")
    assert g.outcome == "hold" and "no company is recorded as running this project" in g.reason
    company(con, "op", "Opco sp. z o.o.", identity_status="unverified")
    store.link_entities(con, "op", "plant", "operates")
    company(con, "abroad", "Abroad Ltd.", identity_status="unverified", country="CA")
    store.link_entities(con, "abroad", "op", "parent_of")
    claim(con, "sec", entity="abroad", level="register_filing", source_name="Abroad, SEC filing")
    g = gate(score(con), "identity_confirmed")
    assert g.outcome == "hold" and "Opco sp. z o.o., which runs Zorb smelter project, has no confirmed register number" in g.reason
    assert "Abroad Ltd., is identified (Abroad, SEC filing)" in g.reason
    company(con, "op", "Opco sp. z o.o.", krs="0000999999")
    g = gate(score(con), "identity_confirmed")
    assert g.outcome == "pass" and "is a project of Opco sp. z o.o., which is confirmed (KRS 0000999999)" in g.reason


def test_linked_claims_reach_the_lead_with_their_companys_name(con):
    company(con, "mill", "Millex S.A.")
    company(con, "up", "Topco S.A.")
    store.link_entities(con, "zorb", "mill", "parent_of")
    store.link_entities(con, "up", "zorb", "parent_of")
    opp(con)
    claim(con, "buys", "buys_target_commodity", entity="mill", statement="Millex buys chromite.", commodity="chrome")
    claim(con, "grant", "grant_received", entity="up", statement="Topco received a grant.")
    s = score(con)
    c = crit(s, "trading", "commodity_fit")
    assert c.low == 9 and "about Millex S.A., its subsidiary" in c.reason          # half strength: 20 x 0.9 x 0.5
    assert "about Millex S.A., its subsidiary)" in s.why_it_fits
    assert len(s.linked_facts) == 1 and "about Topco S.A., its parent" in s.linked_facts[0]
    assert crit(s, "xcelsior", "risk").low == 0                                     # a parent's grant is shown, not scored
    claim(con, "need", "seeking_offtake", entity="up", statement="Topco seeks a buyer.")
    assert "The need is not stated" in score(con).why_it_fits
    company(con, "far", "Farco S.A.")
    claim(con, "far", "buys_target_commodity", entity="far", commodity="chrome", level="register_filing", statement="Farco buys chromite.")
    opp(con, evidence_refs=["far"])
    assert crit(score(con), "trading", "commodity_fit").low == 9 and "Farco" not in score(con).why_it_fits


def test_finance_looks_at_what_a_buyer_sells(con):
    """Supplying ferrochrome to a ferrosilicon maker is a trading idea. A lender would be repaid in ferrosilicon."""
    claim(con, "buys", "buys_target_commodity", commodity="chrome", level="register_filing")
    claim(con, "makes", "commodity", commodity="tin", level="register_filing")
    opp(con, inputs={"commodity": ("chrome", "buys"), "role": ("buyer", "buys")}, businesses=["trading", "xcelsior"])
    s = score(con)
    assert "Commodity: tin" in crit(s, "xcelsior", "commodity_fit").reason and "Commodity: chrome" in crit(s, "trading", "commodity_fit").reason
    con.execute("DELETE FROM claims WHERE evidence_ref='makes'")
    assert not crit(score(con), "xcelsior", "commodity_fit").known


# ---------------------------------------------------------------- a stated reason, and sourced risks
@pytest.mark.parametrize("field,change,ok", [
    ("buys_target_commodity", {}, True), ("tender_issued", {"date_start": "2026-11-01"}, True), ("seeking_offtake", {}, True),
    ("context", {}, False), ("expansion_plan", {}, False), ("seeking_investor", {}, False),       # says nothing about a trade
    ("commodity", {}, False),                                                                     # the buyer sells it: not this deal
    ("buys_target_commodity", {"label": "inferred"}, False), ("buys_target_commodity", {"level": "search_summary"}, False),
    ("buys_target_commodity", {"commodity": "coal"}, False), ("buys_target_commodity", {"assertion": "planned"}, False),
    ("buys_target_commodity", {"published_date": "2022-01-01"}, False),
    ("buys_target_commodity", {"source_name": "Polish court register (KRS), entry 1"}, False)])
def test_the_main_list_needs_a_reason_that_a_source_states(con, field, change, ok):
    claim(con, "idea", "buys_target_commodity", label="inferred", level="register_filing", commodity="chrome")
    opp(con, inputs={"commodity": ("chrome", "idea"), "role": ("buyer", "idea")})
    before = score(con)
    assert not before.main_list and before.rank == 1 and before.low > 0
    assert before.held_because == ["No opened source says that the company buys, sells or needs this. Ask first."]
    claim(con, "x", field, **change)
    s = score(con)
    assert s.main_list is ok and (gate(s, "commercial_reason").outcome == "pass") is ok
    if change.get("published_date"):
        assert "out of date: Source x (2022-01-01)" in s.held_because[0]


def test_a_register_entry_alone_is_no_reason_but_a_linked_company_can_state_it(con):
    claim(con, "krs", "commodity", level="register_filing", commodity="antimony", source_name="Polish court register (KRS), entry 1")
    opp(con, inputs={"commodity": ("antimony", "krs")})
    s = score(con)
    assert not s.main_list and s.low > 0 and "Only a register entry" in s.held_because[0]
    company(con, "mill", "Millex S.A.")
    claim(con, "buys", "buys_target_commodity", entity="mill", commodity="antimony")
    assert not score(con).main_list                           # no recorded link
    store.link_entities(con, "zorb", "mill", "parent_of")
    s = score(con)
    assert s.main_list and "about Millex S.A., its subsidiary" in gate(s, "commercial_reason").reason


def extract(con, entity, krs, day="2026-12-20", proceedings="[]"):
    con.execute("INSERT OR REPLACE INTO krs_extracts (krs, entity_id, name, proceedings, source_url, accessed_date) VALUES (?,?,?,?,?,?)",
                (krs, entity, entity, proceedings, f"https://example.invalid/{krs}", day))


def test_insolvency_passes_only_if_the_register_was_read(con):
    strong(con)
    s = score(con)
    assert gate(s, "insolvency").outcome == "not_checked" and any(u.startswith("Insolvency: not checked") for u in s.unknowns)
    assert s.main_list and s.low > 50                                   # it blocks nothing
    extract(con, "zorb", "0000000001")
    s = score(con)
    g = gate(s, "insolvency")
    assert g.outcome == "pass" and "no entry in the KRS extract of 2026-12-20 (https://example.invalid/0000000001)" in g.reason
    assert not any("nsolvency" in u for u in s.unknowns)
    extract(con, "zorb", "0000000001", day="2026-06-01")
    assert gate(score(con), "insolvency").outcome == "not_checked"      # too old
    extract(con, "zorb", "0000000001", proceedings='[{"kind": "bankruptcy", "opened": "2007-01-19", "closed": ""}]')
    assert gate(score(con), "insolvency").outcome == "hold"             # an entry that no accepted claim explains
    extract(con, "zorb", "0000000001", proceedings='[{"kind": "arrangement", "opened": "2002-05-29", "closed": "2009-02-05"}]')
    g = gate(score(con), "insolvency")
    assert g.outcome == "pass" and "no open entry" in g.reason and "arrangement, closed 2009-02-05" in g.reason
    extract(con, "zorb", "0000000001")
    claim(con, "i", "insolvency_or_restructuring", level="register_filing", statement="A court declared Zorblax bankrupt.")
    assert gate(score(con), "insolvency").outcome == "stop"             # a clean extract never hides a claim


def test_a_projects_register_check_is_about_the_company_that_runs_it(con):
    company(con, "plant", "Zorb smelter project", kind="project", identity_status="unverified")
    company(con, "op", "Opco sp. z o.o.")
    company(con, "top", "Topco S.A.")
    store.link_entities(con, "op", "plant", "operates")
    store.link_entities(con, "top", "op", "parent_of")
    claim(con, "a", entity="plant")
    opp(con, inputs={"commodity": ("chrome", "a")}, entity="plant")
    extract(con, "top", "0000000002")
    g = gate(score(con), "insolvency")
    assert g.outcome == "not_checked" and "no court register extract of Opco sp. z o.o." in g.reason      # the parent's does not do
    extract(con, "op", "0000000003")
    g = gate(score(con), "insolvency")
    assert g.outcome == "pass" and g.reason.startswith("Opco sp. z o.o.: no entry in the KRS extract of 2026-12-20")


def test_no_partner_found_is_not_proof_of_none(con):
    strong(con)
    s = score(con)
    g = gate(s, "trading_partner")
    assert g.outcome == "not_checked" and "not proof that there is none" in g.reason
    assert any(u.startswith("Trading partner: none found") for u in s.unknowns)
    claim(con, "n", "existing_trading_partner", assertion="negated")
    s = score(con)
    assert gate(s, "trading_partner").outcome == "pass" and not any(u.startswith("Trading partner") for u in s.unknowns)


def test_what_a_source_does_say_is_not_hidden(con):
    """Looking for scrap is not looking for a lender, but the held reason must not sound as if nothing was said."""
    claim(con, "feed", "seeking_feedstock", statement="Zorblax seeks scrap.")
    opp(con, inputs={"commodity": ("copper", "feed")}, businesses=["xcelsior"])
    why = score(con).held_because
    assert len(why) == 1 and "seeks money, a partner or buyers for this" in why[0] and "A source does say: Zorblax seeks scrap (Source feed" in why[0]


def test_a_going_concern_warning_is_a_need_and_a_reason_against(con):
    claim(con, "a", commodity="copper")
    claim(con, "gc", "financing_need", statement="Zorblax warns of substantial doubt about its future without more money.")
    opp(con, inputs={"commodity": ("copper", "a")}, businesses=["xcelsior"])
    s = score(con)
    assert crit(s, "xcelsior", "actionability").low > 0
    assert "strongest reason against: Zorblax warns of substantial doubt" in s.why_it_fits
    claim(con, "p", "existing_trading_partner", counterparty_name="Glencore")
    text = score(con).why_it_fits
    assert "strongest reason against: A trading partner" in text and "Also against it: Zorblax warns of substantial doubt" in text


@pytest.mark.parametrize("field,statement", [
    ("context", "The government is holding back a PLN 1 billion grant."), ("current_supplier", "Handlex won the order. Only one bid came in."),
    ("context", "Zorblax lost PLN 1.33 billion in nine months."), ("context", "Zorblax had no sales in the first nine months.")])
def test_sourced_facts_come_before_our_own_ratings(con, field, statement):
    claim(con, "buys", "buys_target_commodity", commodity="chrome")
    opp(con, inputs={"commodity": ("chrome", "buys")})
    assert "our rating" in score(con).why_it_fits.split("strongest reason against:")[1]
    low = score(con).low
    claim(con, "r", field, statement=statement)
    s = score(con)
    assert f"strongest reason against: {statement[:-1]} (" in s.why_it_fits and s.low == low
    claim(con, "r", field, statement=statement, label="inferred")
    assert statement[:-1] not in score(con).why_it_fits.split("strongest reason against:")[1]


def test_no_sanctions_check_is_not_a_pass(con):
    strong(con)
    s = score(con)
    g = gate(s, "sanctions")
    assert g.outcome == "not_checked" and g.reason.startswith("Not checked") and s.main_list and s.low > 50
    assert any(u.startswith("Sanctions: not checked") for u in s.unknowns)
    strong(con, inputs={"sanctions_finding": ("none", "a")})
    s = score(con)
    assert gate(s, "sanctions").outcome == "pass" and not any("anctions" in u for u in s.unknowns)


def test_buying_a_material_is_a_practice_that_lasts_and_its_age_is_said(con):
    opp(con)
    claim(con, "b", "buys_target_commodity", commodity="chrome", published_date="2024-12-24")
    c = crit(score(con), "trading", "actionability")
    assert c.low == 9 and "24 months old" in c.reason
    claim(con, "b", "buys_target_commodity", commodity="chrome", published_date="2023-11-24")
    assert crit(score(con), "trading", "actionability").low == 0
    assert RUB["expiry"]["seeking_offtake"]["months"] == RUB["expiry"]["seeking_feedstock"]["months"] == 12


# ---------------------------------------------------------------- the command
def test_the_leads_command(con, monkeypatch, capsys):
    from cmm import db, pipeline

    strong(con)
    monkeypatch.setattr(db, "connect", lambda *a, **k: con)
    assert pipeline.main(["leads"]) == 0
    assert "Opportunity o1" in capsys.readouterr().out
    assert pipeline.main(["leads", "--id", "o1", "--weight", "deal_size=30"]) == 0
    out = capsys.readouterr().out
    assert "strongest reason against" in out and "[pass] Identity confirmed" in out
    assert pipeline.main(["leads", "--weight", "nonsense=3"]) == 2


def test_a_persons_hold_keeps_the_score_but_leaves_the_main_list(con):
    strong(con)
    before = score(con)
    assert before.main_list
    details = json.dumps({"hold_reason": "No grades are published."})
    con.execute("INSERT OR REPLACE INTO opportunity_details(opportunity_id, details) VALUES (?,?)", (before.opportunity_id, details))
    after = score(con)
    assert not after.main_list and after.held_because[0] == "Held after review (our view): No grades are published."
    assert (after.low, after.high) == (before.low, before.high)
