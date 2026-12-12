import pytest
from dataclasses import replace

from cmm.calculator import DealInputs, breakeven_shortfall, irr, npv, run_deal, sensitivity

BASE = DealInputs(advance=20_000_000, interest_rate=0.10, arrangement_fee=0.02, production_tpy=(60_000,),
                  offtake_share=0.5, base_price_usd_t=250, trading_margin_usd_t=8, offtake_years=5,
                  repayment_years=4, discount_rate=0.12)


def test_readme_worked_example_reproduces_exactly():
    r = run_deal(BASE)
    cfs = [round(x.total_cf) for x in r.rows]
    assert cfs == [-19_600_000, 7_240_000, 6_740_000, 6_240_000, 5_740_000, 240_000]
    assert [round(x.financing_cf) for x in r.rows] == [-19_600_000, 7_000_000, 6_500_000, 6_000_000, 5_500_000, 0]
    assert [round(x.trading_cf) for x in r.rows][1:] == [240_000] * 5
    assert round(r.irr * 100, 2) == 13.15
    assert round(r.moic, 3) == 1.337
    assert round(r.payback_years, 2) == 2.90
    assert r.peak_capital_at_risk == pytest.approx(19_600_000)
    assert round(r.npv) == 462_937
    assert r.written_off == 0
    assert round(r.financing_income) == 5_400_000   # 5.0m interest + 0.4m fee
    assert round(r.trading_income) == 1_200_000
    assert round(breakeven_shortfall(BASE) * 100, 1) == 49.4


def test_irr_matches_npv_zero():
    cfs = [-100, 30, 40, 50, 20]
    r = irr(cfs)
    assert abs(npv(r, cfs)) < 1e-6


def test_irr_none_when_no_sign_change():
    assert irr([100, 10, 10]) is None


def test_pln_advance_converted():
    a = run_deal(replace(BASE, advance=73_000_000, currency="PLN", fx_pln_per_usd=3.65))
    assert a.rows[0].financing_cf == pytest.approx(-20_000_000 * 0.98)


def test_shortfall_creates_arrears_and_writeoff():
    r = run_deal(replace(BASE, shortfall=0.6))
    assert r.written_off > 0
    assert r.net_profit < 0


def test_shortfall_lowers_irr():
    # Nominal profit can rise with a moderate shortfall (unpaid interest
    # capitalises and is collected later), but the IRR must fall.
    irrs = [run_deal(replace(BASE, shortfall=s)).irr for s in (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6)]
    assert irrs == sorted(irrs, reverse=True)


def test_breakeven_is_zero_profit_point():
    be = breakeven_shortfall(BASE)
    assert abs(run_deal(replace(BASE, shortfall=be)).net_profit) < 50


def test_price_scenarios():
    up = run_deal(replace(BASE, price_scenario="up", shortfall=0.4))
    flat = run_deal(replace(BASE, shortfall=0.4))
    down = run_deal(replace(BASE, price_scenario="down", shortfall=0.4))
    assert up.net_profit > flat.net_profit > down.net_profit


def test_cash_mode_uses_revenue_share():
    r = run_deal(replace(BASE, repayment_mode="cash", cash_debt_service_share=0.25))
    # capacity = 60,000 t x 250 x 25% = 3.75m < 7.0m due in year 1
    assert r.rows[1].financing_cf == pytest.approx(3_750_000)


def test_sensitivity_grid_shape():
    s = sensitivity(BASE)
    assert len(s["irr"]) == len(s["shortfalls"]) and all(len(r) == len(s["margins"]) for r in s["irr"])
    assert s["irr"][0][2] == pytest.approx(run_deal(BASE).irr)


def test_bad_mode_raises():
    with pytest.raises(ValueError):
        run_deal(replace(BASE, repayment_mode="barter"))
