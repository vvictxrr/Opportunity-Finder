"""The frame around every page: menu, footer, database connection, plain error messages."""
from __future__ import annotations

import importlib
import sqlite3

import streamlit as st

from ..config import load_config
from ..curated import CuratedError
from ..safe import esc
from . import common, jobs

# group: [(module, title, icon)]
PAGES = {
    "Leads": [("opportunities", "Opportunities", "format_list_numbered"), ("detail", "Detail", "description"),
              ("map_page", "Map of Poland", "map"), ("changes", "What changed", "update")],
    "Market": [("trade", "Trade data", "bar_chart"), ("policy", "Policy and funding", "account_balance"),
               ("tenders", "Tenders", "gavel")],
    "Work": [("review", "Review", "fact_check"), ("run_page", "Run", "play_circle"), ("sources", "Sources health", "monitor_heart"),
             ("watchlist", "Company watchlist", "visibility"), ("settings_page", "Settings", "settings")],
}
URLS = {"map_page": "map", "run_page": "run", "settings_page": "settings"}


def main(first: str = "opportunities") -> None:
    """`first` is the page shown when the address names none (the tests use it)."""
    cfg = load_config()
    st.set_page_config(page_title=cfg["app_name"], page_icon=":material/travel_explore:", layout="wide")
    # Streamlit forgets the filters of a page when you leave it. These stay.
    for k in [k for k in st.session_state if str(k).startswith("keep_")]:
        st.session_state[k] = st.session_state[k]
    menu = {}
    for group, pages in PAGES.items():
        for name, title, icon in pages:
            page = st.Page(_runner(name, cfg), title=title, icon=f":material/{icon}:", url_path=URLS.get(name, name), default=name == first)
            common.PAGES[name] = page
            menu.setdefault(group, []).append(page)
    chosen = st.navigation(menu)
    with st.sidebar:
        st.markdown(f"**{esc(cfg['app_name'])}**")
        running = jobs.current()
        if running:
            st.caption(f":material/hourglass_top: Running now: {esc(running['label'])}")
    chosen.run()
    st.divider()
    st.caption(esc(cfg["ui"]["footer"]))


def _runner(name: str, cfg: dict):
    def show():
        con = None
        try:
            con = common.connect()
            importlib.import_module(f"{__package__}.{name}").render(con, cfg)
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) and "busy" not in str(e):
                raise
            st.warning("The database is busy, probably because a run is saving its results. Nothing is lost. Wait a few seconds, then press the button.")
            st.button("Try again", key="busy_again")
        except sqlite3.DatabaseError as e:
            st.error(f"The database file cannot be read ({esc(e)}). Close the dashboard, rename the file {esc(cfg['paths']['db'])}, and start "
                     "again: a new one is made. Then load your saved status and notes on the Settings page.")
        except CuratedError as e:
            st.error("The checked country files hold a mistake, so they were not loaded:")
            st.code(str(e), language=None)
        finally:
            if con is not None:
                con.close()
    show.__name__ = name
    return show
