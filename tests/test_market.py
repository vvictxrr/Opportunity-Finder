"""Market tables, buyer estimates, chrome netback and the deal preset.

Expected numbers are worked out by hand in the comments, or read straight from
research/trade_data_poland.csv. Nothing goes online."""
import argparse
import copy
import csv
from dataclasses import replace

import pytest

from cmm import calculator, db, store
from cmm.commands import market as commands
from cmm.config import load_config, resolve
from cmm.market import NetbackInputs, buyer_estimates, ensure_trade_data, netback, netback_inputs, trade_view
from cmm.market.netback import INPUTS, break_even_fob, delivered_price, sensitivity_table
from cmm.market.trade import AGGREGATES
from cmm.sources.trade_file import read_rows

CSV = resolve("research/trade_data_poland.csv")


@pytest.fixture
def con(tmp_path):
    c = db.connect(str(tmp_path / "t.sqlite"))
    yield c
    c.close()


@pytest.fixture
def cfg():
    return copy.deepcopy(load_config())


def flow(**kw):
    return {"source": "comtrade", "partner_basis": "origin", "reporter": "PL", "flow": "import", "hs_code": "2610",
            "period": "2025", "accessed_date": "2026-12-28", **kw}


def pick(rows, period, partner):
    return next(r for r in rows if r["period"] == period and r["partner"] == partner)


# ---------------------------------------------------------------- trade
def test_chrome_ore_2025_matches_the_research_file(con):
    v = trade_view(con, "2610")
    assert v["years"] == ["2021", "2022", "2023", "2024", "2025"]
    world = v["totals"]["origin"]["2025"]["WORLD"]
    assert world["quantity_t"] == 7463.84 and world["value"] == 4915708 and world["currency"] == "USD"
    za = pick(v["by_origin"], "2025", "South Africa")
    assert za["quantity_t"] == 5061.76
    assert za["share_pct"] == pytest.approx(67.817, abs=0.001)          # 5,061.76 / 7,463.84
    assert za["unit_value"] == pytest.approx(634.73, abs=0.005)         # 3,212,858 / 5,061.76
    direct = pick(v["by_dispatch"], "2025", "South Africa")
    assert direct["quantity_t"] == 100 and direct["currency"] == "EUR"
    assert direct["share_pct"] == pytest.approx(1.4016, abs=0.0001)     # 100 / 7,134.954
    assert pick(v["by_dispatch"], "2025", "Germany")["quantity_t"] == 3867.025
    newest = v["south_africa"][0]
    assert newest["period"] == "2025"
    assert newest["origin"]["share_pct"] == za["share_pct"] and newest["dispatch"]["share_pct"] == direct["share_pct"]


def test_every_total_matches_the_research_file(con):
    with open(CSV, encoding="utf-8", newline="") as f:
        raw = [r for r in csv.DictReader(f) if r["flow"] == "import" and r["origin"] == "World"]
    checked = 0
    for hs in sorted({r["hs"] for r in raw}):
        v = trade_view(con, hs)
        for r in (r for r in raw if r["hs"] == hs):
            basis = "dispatch" if r["description"].startswith("[Comext") else "origin"
            total = v["totals"][basis][r["year"]]["WORLD"]
            assert total["quantity_t"] == (float(r["weight_t"]) if r["weight_t"] else None)
            assert total["value"] == float(r["value_eur"] or r["value_usd"])
            checked += 1
    assert checked == len(raw) > 300


def test_partners_add_up_and_totals_are_not_partners(con):
    v = trade_view(con, "2610")
    for key, basis in (("by_origin", "origin"), ("by_dispatch", "dispatch")):
        assert not {r["partner_code"] for r in v[key]} & set(AGGREGATES)
        assert {r["currency"] for r in v[key]} == {"USD" if basis == "origin" else "EUR"}
        for y in v["years"]:
            part = [r for r in v[key] if r["period"] == y]
            assert sum(r["quantity_t"] for r in part) == pytest.approx(v["totals"][basis][y]["WORLD"]["quantity_t"], rel=0.001)
            assert sum(r["share_pct"] for r in part) == pytest.approx(100, abs=0.1)
    assert any("Do not add them together" in w for w in v["warnings"])
    assert any("partly estimated" in w for w in v["warnings"])
    assert v["sources"] and all(s["url"].startswith("https://") and s["accessed_date"] for s in v["sources"])


@pytest.mark.parametrize("hs", ["8110", "811010"])
def test_the_2021_antimony_figure_is_flagged_and_gets_no_share(con, hs):
    v = trade_view(con, hs)
    bad = pick(v["by_origin"], "2021", "Czechia")
    assert bad["quantity_t"] == 7889.24 and not bad["usable"] and bad["share_pct"] is None
    assert not v["totals"]["origin"]["2021"]["WORLD"]["usable"]
    assert v["south_africa"][-1]["origin"]["share_pct"] is None
    assert v["south_africa"][-1]["origin"]["note"].startswith("not usable")
    assert any("do not use" in w for w in v["warnings"])
    assert v["totals"]["origin"]["2025"]["WORLD"]["usable"]
    assert v["south_africa"][-1]["dispatch"]["share_pct"] == 0           # Comext has no such fault


def test_a_missing_weight_stays_unknown(con):
    v = trade_view(con, "2701")
    y2023 = next(s for s in v["south_africa"] if s["period"] == "2023")
    assert y2023["origin"]["world_t"] is None and y2023["origin"]["share_pct"] is None
    assert y2023["origin"]["quantity_t"] == pytest.approx(1_390_084, abs=1)
    assert any("2023" in g and "no total weight" in g for g in v["gaps"])


def test_a_code_one_source_lacks_is_a_gap(con):
    v = trade_view(con, "27011210")
    assert v["by_origin"] == [] and v["by_dispatch"]
    assert any(g.startswith("Comtrade") and "not pulled" in g for g in v["gaps"])


def test_unknown_code_or_reporter_gives_an_empty_answer_not_an_error(con):
    for args in (("9999", "PL"), ("2610", "DE")):
        v = trade_view(con, args[0], reporter=args[1])
        assert v["by_origin"] == v["by_dispatch"] == v["years"] == [] and v["gaps"]
    with pytest.raises(ValueError):
        trade_view(con, "2610", years=0)


def test_years_limits_the_span_and_a_missing_year_is_a_gap(con):
    assert trade_view(con, "2610", years=2)["years"] == ["2024", "2025"]
    v = trade_view(con, "2610", years=6)
    assert v["years"][0] == "2020" and any("2020: no total" in g for g in v["gaps"])


def test_newer_rows_are_not_overwritten_and_missing_sources_are_filled(con):
    store.save_trade_flows(con, [flow(partner="WORLD", quantity_t=8000, value_usd=5e6),
                                 flow(partner="ZA", quantity_t=6000, value_usd=4e6),
                                 flow(partner="WORLD", quantity_t=9.0, value_usd=1, period="2026-01")])
    v = trade_view(con, "2610")
    assert v["totals"]["origin"]["2025"]["WORLD"]["quantity_t"] == 8000
    assert pick(v["by_origin"], "2025", "South Africa")["share_pct"] == 75
    assert v["totals"]["dispatch"]["2025"]["WORLD"]["quantity_t"] == 7134.954       # Comext came from the file
    assert ensure_trade_data(con, "2610") == 0


def test_a_country_saved_by_name_and_by_code_counts_once(con):
    store.save_trade_flows(con, [flow(partner="WORLD", quantity_t=100, value_usd=1000),
                                 flow(partner="South Africa", quantity_t=40, value_usd=400),
                                 flow(partner="ZA", quantity_t=50, value_usd=500)])
    v = trade_view(con, "2610")
    za = [r for r in v["by_origin"] if r["partner"] == "South Africa"]
    assert len(za) == 1 and za[0]["quantity_t"] == 50
    assert any("two different rows" in w for w in v["warnings"])


def test_zero_tonnes_give_no_unit_value_and_no_share(con):
    store.save_trade_flows(con, [flow(partner="WORLD", quantity_t=0, value_usd=10),
                                 flow(partner="ZA", quantity_t=0, value_usd=10)])
    row = pick(trade_view(con, "2610")["by_origin"], "2025", "South Africa")
    assert row["unit_value"] is None and row["share_pct"] is None


def test_every_partner_in_the_file_is_known():
    rows, unknown = read_rows(CSV, "PL")
    with open(CSV, encoding="utf-8", newline="") as f:
        assert unknown == [] and len(rows) == sum(1 for _ in csv.DictReader(f))


# ---------------------------------------------------------------- estimates
def entry(**kw):
    ok = {"unit": "t of x", "opened": True, "source_name": "S", "source_url": "https://example.org", "accessed_date": "2026-12-28"}
    return {"buyer": "B", "commodity": "c", "hs_codes": ["1"], "capacity": {**ok, "low": 100, "base": 200, "high": 300},
            "intensity": {**ok, "low": 0.5, "base": 1.0, "high": 2.0}, "would_change_it": "w", **kw}


def test_coking_coal_estimate_by_hand(con):
    e = buyer_estimates(con, "27011210")[0]
    assert e["label"] == "estimate" and e["claim_label"] == "inferred"
    assert e["low"] == 4_000_000                                        # 3.2 Mt x 1.25
    assert e["base"] == pytest.approx(3_200_000 / 0.70, abs=5)          # 4,571,429
    assert e["high"] == pytest.approx(4_000_000 / 0.70, abs=5)          # 5,714,286
    assert e["formula"] and e["would_change_it"] and "not open demand" in e["caution"]
    assert all(i["source_url"].startswith("https://") and i["accessed_date"] for i in e["inputs"])


def test_low_base_high_by_hand():
    e = buyer_estimates(None, "1", {"market": {"estimates": [entry()]}})[0]
    assert (e["low"], e["base"], e["high"]) == (50, 200, 600)


@pytest.mark.parametrize("hs", ["2610", "720292", "8104", "282580", "2602"])
def test_no_source_means_not_estimated(con, hs):
    for e in buyer_estimates(con, hs):
        assert e["status"] == "not estimated" and e["why"]
        assert e["low"] is e["base"] is e["high"] is None


@pytest.mark.parametrize("change", [
    {"opened": False}, {"opened": "yes"}, {"source_url": ""}, {"accessed_date": ""}, {"base": 0}, {"low": -1},
    {"base": None}, {"base": float("nan")}, {"low": 500},
])
@pytest.mark.parametrize("which", ["capacity", "intensity"])
def test_an_input_without_a_proper_source_or_number_is_refused(which, change):
    e = entry()
    e[which] = {**e[which], **change}
    out = buyer_estimates(None, "1", {"market": {"estimates": [e]}})[0]
    assert out["status"] == "not estimated" and out["base"] is None


# ---------------------------------------------------------------- netback
HAND = NetbackInputs(fob_usd_t=300, export_tax_pct=0.10, ocean_freight_usd_t=60, insurance_pct=0.01, duty_pct=0.05,
                     port_costs_eur_t=20, processing_eur_t=40, inland_eur_t=30, finance_rate_pa=0.073, finance_days=100,
                     loss_pct=0.05, fx_usd_per_eur=1.2, hub_price_eur_t=500, hub_delivery_eur_t=15,
                     other_delivery_eur_t=25, other_origins=(("Pakistan", 600.0),))


def test_netback_by_hand():
    r = netback(HAND)
    line = {x["label"]: x["eur_t"] for x in r.lines}
    assert r.cif_usd_t == pytest.approx(393.9)                          # 300 + 30 tax + 60 + 1% of 390
    assert line["FOB price"] == 250 and line["Export tax"] == 25 and line["Ocean freight"] == 50
    assert line["Insurance"] == pytest.approx(3.25)                     # 3.90 / 1.2
    assert line["EU duty"] == pytest.approx(16.4125)                    # 393.9 / 1.2 = 328.25, x 5%
    assert line["Finance"] == pytest.approx(6.89325)                    # 344.6625 x 7.3% x 100 / 365
    assert r.delivered_eur_t == pytest.approx(464.795526)               # 441.55575 / 0.95
    assert line["Losses"] == pytest.approx(23.239776)
    assert sum(line.values()) == pytest.approx(r.delivered_eur_t)
    assert r.delivered_usd_t == pytest.approx(557.754632)               # x 1.2
    hub, pakistan = r.comparisons
    assert hub["rival_delivered_eur_t"] == 515 and hub["margin_eur_t"] == pytest.approx(50.204474)
    assert hub["margin_usd_t"] == pytest.approx(60.245368)
    assert hub["margin_pct_of_rival"] == pytest.approx(9.748442, abs=1e-5)
    assert pakistan["rival_delivered_eur_t"] == 625 and pakistan["margin_eur_t"] == pytest.approx(160.204474)


def test_break_even_fob_by_hand():
    # One more USD of FOB adds 1.10 x 1.01 / 1.2 x 1.05 x 1.02 / 0.95 = 1.04375526 EUR
    fob = netback(HAND).comparisons[0]["break_even_fob_usd_t"]
    assert fob == pytest.approx(300 + 50.204474 / 1.04375526, abs=1e-4)
    assert delivered_price(replace(HAND, fob_usd_t=fob)) == pytest.approx(515)


def test_break_even_can_be_impossible():
    c = netback(replace(HAND, hub_price_eur_t=50)).comparisons[0]
    assert c["break_even_fob_usd_t"] < 0 and not c["break_even_possible"] and c["margin_eur_t"] < 0


def test_all_zero_inputs():
    z = NetbackInputs(**{k: 0.0 for k in INPUTS if k != "fx_usd_per_eur"}, fx_usd_per_eur=1.0)
    r = netback(z)
    assert r.delivered_eur_t == 0 and r.comparisons[0]["margin_eur_t"] == 0
    assert r.comparisons[0]["margin_pct_of_rival"] is None and all(s["swing_eur_t"] == 0 for s in r.sensitivity)


@pytest.mark.parametrize("name", list(INPUTS))
def test_negative_inputs_are_refused(name):
    with pytest.raises(ValueError, match=name):
        netback(replace(HAND, **{name: -0.01}))


@pytest.mark.parametrize("change", [
    {"fx_usd_per_eur": 0}, {"loss_pct": 1.0}, {"duty_pct": 5}, {"insurance_pct": 3}, {"fob_usd_t": float("nan")},
    {"fob_usd_t": "300"}, {"other_origins": (("X", -1.0),)}, {"product": "coal"}, {"port": "Hamburg"},
])
def test_impossible_inputs_are_refused(change):
    with pytest.raises(ValueError):
        netback(replace(HAND, **change))


def test_sensitivity_moves_one_input_at_a_time():
    table = {r["input"]: r for r in sensitivity_table(HAND, {"duty_pct": 0.05})}
    # Inland 30 +/- 3 EUR, divided by 0.95: the margin moves by 3.157895
    assert (table["inland_eur_t"]["low_value"], table["inland_eur_t"]["high_value"]) == (27, 33)
    assert table["inland_eur_t"]["margin_at_low_eur_t"] == pytest.approx(50.204474 + 3.157895)
    assert table["inland_eur_t"]["margin_at_high_eur_t"] == pytest.approx(50.204474 - 3.157895)
    # Hub price 500 +/- 50 goes straight to the margin
    assert table["hub_price_eur_t"]["swing_eur_t"] == pytest.approx(100)
    # Duty 5% to 10% adds 16.4125 x 1.02 / 0.95 = 17.621842
    assert table["duty_pct"]["margin_at_high_eur_t"] == pytest.approx(50.204474 - 17.621842)
    assert table["duty_pct"]["low_value"] == 0
    swings = [r["swing_eur_t"] for r in sensitivity_table(HAND)]
    assert swings == sorted(swings, reverse=True)
    for bad in (0, -0.1, 2):
        with pytest.raises(ValueError):
            sensitivity_table(HAND, change=bad)


def test_defaults_are_labelled_and_the_references_match_the_data(con, cfg):
    i = netback_inputs(cfg)
    r = netback(i)
    for d in r.inputs:
        assert d["unit"] and d["label"] in ("illustrative", "market reference", "check")
        assert d["label"] == "illustrative" or (d["source_url"].startswith("https://") and d["as_of"])
    label = {d["input"]: d["label"] for d in r.inputs}
    assert label["duty_pct"] == "check" and label["ocean_freight_usd_t"] == "illustrative"
    assert "illustrative" in r.warnings[0]
    v = trade_view(con, "2610")
    de, nl = (pick(v["by_dispatch"], "2025", c) for c in ("Germany", "Netherlands"))
    assert i.hub_price_eur_t == pytest.approx((de["value"] + nl["value"]) / (de["quantity_t"] + nl["quantity_t"]), abs=0.01)
    for name, price in i.other_origins:
        assert price == pytest.approx(pick(v["by_dispatch"], "2025", name)["unit_value"], abs=0.01)
    assert i.fob_usd_t == pytest.approx(62230.823 / 175, abs=0.01)
    assert {"duty_pct", "export_tax_pct"} <= {s["input"] for s in r.sensitivity}      # both start at zero


def test_a_changed_input_loses_its_source(cfg):
    r = netback(replace(netback_inputs(cfg), fob_usd_t=300.0))
    fob = next(d for d in r.inputs if d["input"] == "fob_usd_t")
    assert fob["label"] == "your input" and fob["source_url"] == ""
    with pytest.raises(ValueError, match="unknown input"):
        netback_inputs(cfg, freight=3)


def test_port_and_product_settings_apply(cfg):
    s = cfg["market"]["netback"]
    s["by_port"] = {"Gdynia": {"inland_eur_t": {"value": 33.0, "label": "illustrative"}}}
    s["by_product"] = {"foundry chromite sand": {"processing_eur_t": {"value": 55.0, "label": "illustrative"}}}
    i = netback_inputs(cfg, product="foundry chromite sand", port="Gdynia")
    assert (i.inland_eur_t, i.processing_eur_t) == (33, 55)
    assert netback_inputs(cfg).inland_eur_t == 30


# ---------------------------------------------------------------- deal preset
def test_larvotto_pattern_by_hand(cfg):
    p = calculator.deal_presets(cfg)["larvotto_pattern"]
    i = p.inputs
    assert p.label == "example" and "not the group's terms" in p.note
    assert (i.advance, i.currency, i.interest_rate, i.offtake_years) == (4_000_000, "USD", 0.12, 7)
    r = calculator.run_deal(i)
    # Principal 1.0m a year for 4 years, interest 0.48, 0.36, 0.24, 0.12m, trading 5,000 t x USD 40 = 0.2m a year
    assert [round(x.total_cf) for x in r.rows] == [-4_000_000, 1_680_000, 1_560_000, 1_440_000, 1_320_000, 200_000, 200_000, 200_000]
    assert round(r.financing_income) == 1_200_000 and round(r.trading_income) == 1_400_000
    assert round(r.net_profit) == 2_600_000 and r.written_off == pytest.approx(0, abs=1e-6)
    assert calculator.run_deal(replace(i, trading_margin_usd_t=0)).irr == pytest.approx(0.12, abs=1e-6)
    for name, d in p.sources.items():
        assert d["label"] == "illustrative" or d["source_url"].startswith("https://"), name


def test_calculator_with_nothing_lent_or_nothing_produced(cfg):
    i = calculator.deal_presets(cfg)["larvotto_pattern"].inputs
    nothing = calculator.run_deal(replace(i, advance=0, trading_margin_usd_t=0))
    assert nothing.net_profit == 0 and nothing.moic == 0
    dry = calculator.run_deal(replace(i, production_tpy=(0,)))
    assert dry.net_profit == -4_000_000
    assert dry.written_off == pytest.approx(4_000_000 * 1.12 ** 7)      # unpaid interest is added to the debt
    loss = calculator.run_deal(replace(i, trading_margin_usd_t=-40))
    assert round(loss.trading_income) == -1_400_000


# ---------------------------------------------------------------- commands
@pytest.fixture
def cli(tmp_path, monkeypatch, capsys):
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda path=None: real(str(tmp_path / "cli.sqlite")))

    def run(*argv):
        parser = argparse.ArgumentParser()
        commands.register(parser.add_subparsers())
        args = parser.parse_args(argv)
        code = args.func(args)
        return code, capsys.readouterr().out

    return run


def test_trade_command(cli):
    code, out = cli("trade", "2610")
    assert not code
    assert "5,062" in out and "67.8%" in out and "1.4%" in out and "Do not add them together" in out
    assert "not usable" in cli("trade", "8110")[1]
    assert cli("trade", "9999")[0] == 1
    assert cli("trade", "2610", "--years", "0")[0] == 1


def test_netback_command(cli):
    code, out = cli("netback", "--port", "swinoujscie", "--set", "fob_usd_t=320")
    assert not code and "Świnoujście" in out and "your input" in out and "illustrative" in out and "Break-even" in out
    for bad in ("fob_usd_t=-1", "fob_usd_t=abc", "nonsense=1", "fob_usd_t", "other_origins=3"):
        assert cli("netback", "--set", bad)[0] == 1


def test_estimates_command(cli):
    code, out = cli("estimates")
    assert not code and "[estimate]" in out and "[not estimated]" in out
    assert "not estimated" in cli("estimates", "2610")[1]
