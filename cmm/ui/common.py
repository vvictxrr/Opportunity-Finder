"""Pieces that several pages share. Text from documents, files or people goes through safe.esc().

HTML is used only for the score bar, and only with numbers."""
from __future__ import annotations

import streamlit as st

from .. import db, store
from ..claim_fields import SPECS
from ..curated import entity_listing, opportunity_details
from ..safe import esc, link
from ..scoring import score_opportunities

PAGES: dict = {}             # module name -> st.Page, filled by shell.main()

# Colours: the default palette of the dataviz guide. Blue is the subject, grey the rest.
BLUE, ORANGE, GREY, INK, SOFT, GRID = "#257de0", "#f47230", "#a3a3a3", "#191919", "#666666", "#e7e7e7"

LEVELS = {"register_filing": "●●●● Register or filing", "full_document": "●●●○ Full document",
          "news_article": "●●○○ News article", "search_summary": "●○○○ Search summary only"}
LABELS = {"stated": "Stated by the source", "inferred": "Our inference", "unverified": "Unverified"}
ASSERTIONS = {"asserted": "", "negated": "The source says NO", "planned": "Only planned", "conditional": "Conditional",
              "ended": "Has ended", "reported_by_others": "Reported by others"}
TYPES = {"offtake": "Sell to them", "supply": "Buy from or supply them", "financing": "Finance them", "feedstock": "Process their material"}
KINDS = {"company": "Private company", "project": "Project", "site": "Site", "public_body": "Public body", "other": "Market, no single company"}
NOT_STATED = "Not stated"

MAIN, HELD, ASIDE, AGAINST = "main", "held", "aside", "against"
STATE_WORDS = {MAIN: ":material/check_circle: On the main list", HELD: ":material/pause_circle: Idea to check first",
               ASIDE: ":material/inventory_2: Set aside by you", AGAINST: ":material/block: Not recommended"}


def connect():
    return db.connect()


def business_label(cfg: dict, key: str) -> str:
    b = cfg["rubric"]["businesses"].get(key)
    return b["label"] if b else key


def goto(page: str, **query) -> None:
    st.switch_page(PAGES[page], query_params=query)


def open_lead(opportunity_id: str) -> None:
    goto("detail", id=opportunity_id)


# ---------------------------------------------------------------- trial weights
def trial_weights(cfg: dict) -> dict:
    """The slider values, only where they differ from the standard."""
    return {k: st.session_state[f"keep_w_{k}"] for k, c in cfg["rubric"]["criteria"].items()
            if st.session_state.get(f"keep_w_{k}", c["weight"]) != c["weight"]}


def scores(con, cfg: dict) -> list:
    """With the trial weights if there are any. If all are zero, the standard ones."""
    w = trial_weights(cfg)
    try:
        return score_opportunities(con, cfg, weights=w or None)
    except ValueError:
        st.warning("At least one weight must be above zero. The standard weights are used for now.")
        return score_opportunities(con, cfg)


def trial_banner(cfg: dict, key: str) -> None:
    if trial_weights(cfg):
        a, b = st.columns([4, 1], vertical_alignment="center")
        a.info("You are looking at a trial with your own weights. Reports and stored rankings keep the standard weights.")
        if b.button("Standard weights", key=f"reset_{key}"):
            for k in cfg["rubric"]["criteria"]:
                st.session_state.pop(f"keep_w_{k}", None)
            st.rerun()


# ---------------------------------------------------------------- one line per opportunity
def rows(con, cfg: dict) -> list[dict]:
    """Every scored opportunity with what the list, the filters and the map need."""
    opps = {o["id"]: o for o in store.list_opportunities(con)}
    if not opps:
        return []
    levels = {c["id"]: c["evidence_level"] for c in store.list_claims(con)}
    out = []
    for s in scores(con, cfg):
        o, d = opps[s.opportunity_id], opportunity_details(con, s.opportunity_id)
        e = store.get_entity(con, o["entity_id"]) or {}
        listed = entity_listing(con, o["entity_id"])
        used = [levels[i] for i in s.claim_ids if i in levels]
        out.append({
            "id": o["id"], "score": s, "opp": o, "entity": e, "details": d, "listing": listed, "status": o["pipeline_status"],
            "state": AGAINST if o["not_recommended"] or not s.rank else ASIDE if o["pipeline_status"] in ("Parked", "Rejected") else MAIN if s.main_list else HELD,
            "type": TYPES.get(d.get("type"), d.get("type") or NOT_STATED),
            "company_type": "Listed company" if listed else KINDS.get(e.get("kind"), NOT_STATED),
            "commodities": d.get("commodity") or [], "region": d.get("region") or NOT_STATED,
            "level": min(used, key=list(LEVELS).index) if used else "",
        })
    return out


def points(v: float) -> str:
    return f"{v:.1f}".removesuffix(".0")


def score_bar(low: float, high: float, top: float = 100) -> None:
    """A track from 0 to `top`: the solid part is certain, the striped part depends on what is unknown."""
    low, high, top = float(low), float(high), float(top) or 1.0
    a, b = 100 * low / top, 100 * max(0.0, high - low) / top
    st.html(f'<div role="img" aria-label="From {points(low)} to {points(high)} of {points(top)}" style="height:10px;border-radius:5px;'
            f'background:#e7e7e7;display:flex;overflow:hidden;max-width:560px">'
            f'<div style="width:{a:.2f}%;background:{BLUE}"></div>'
            f'<div style="width:{b:.2f}%;background:repeating-linear-gradient(45deg,#cce3fd 0 4px,#84b9f3 4px 6px)"></div></div>')


def score_words(low: float, high: float) -> str:
    return points(low) if abs(high - low) < 0.05 else f"{points(low)} to {points(high)}"


# ---------------------------------------------------------------- one fact with its evidence
def field_label(name: str) -> str:
    return SPECS[name].label if name in SPECS else "Background" if name == "context" else name.replace("_", " ")


def dates(c: dict) -> str:
    return ", ".join([f"published {c['published_date']}" if c["published_date"] else "no publication date",
                      f"read {c['accessed_date']}" if c["accessed_date"] else "reading date not recorded"])


def fact(c: dict, about: str = "") -> None:
    """Fact, quote, translation, label, evidence level, dates, link. `about` names the company if it is another one."""
    head = f"**About {esc(about)}:** " if about else ""
    st.markdown(f"{head}**{esc(c['statement'] or c['value_text'] or field_label(c['field']))}**")
    if c["quote_original"]:
        lang = f" ({esc(c['quote_lang'])})" if c["quote_lang"] and c["quote_lang"] != "en" else ""
        st.markdown(f"Original{lang}: “{esc(c['quote_original'])}”")
    if c["quote_english"] and c["quote_english"] != c["quote_original"]:
        how = "translated by a person" if c["translation_status"] == "human" else "machine translation"
        st.markdown(f"English, **{how}**: “{esc(c['quote_english'])}”")
    said = ASSERTIONS.get(c["assertion"], c["assertion"])
    small([
        " · ".join(x for x in (field_label(c["field"]), LABELS[c["label"]], LEVELS[c["evidence_level"]], said and f"**{said}**") if x),
        f"{link(c['source_name'] or 'Source', c['source_url'])} · {esc(dates(c))}"
        + (" · the exact page is not certain" if c["url_uncertain"] else "")
        + (f" · checked by {esc(c['reviewed_by'])}" if c["reviewed_by"] else "")])


def small(lines) -> None:
    """Small but dark text, for what the reader must be able to check. (Captions are pale.)"""
    st.markdown("  \n".join(f":small[{x}]" for x in lines if x))


def bullets(items) -> None:
    st.markdown("\n".join(f"- {esc(x)}" for x in items))


def first_steps(con) -> bool:
    """On an empty database: say what to click, and return True."""
    if store.list_opportunities(con):
        return False
    st.info("**Nothing is loaded yet.** Press the button. It loads the checked Polish facts that come with the tool. It takes a few "
            "seconds, costs nothing and does not go online.")
    if st.button("Load the checked facts", type="primary", icon=":material/download:"):
        from ..config import load_config
        from ..curated import sync_curated
        from . import snapshots

        cfg = load_config()
        with st.spinner("Loading..."):
            sync_curated(con, cfg)
            snapshots.save(con, cfg, "First load")
        st.rerun()
    st.caption("Next, the Run page can look for new documents.")
    return True
