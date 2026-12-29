"""Deal calculator for a prepayment or offtake-linked financing.

Pure functions, no I/O. All money in USD; a PLN advance is converted at the
given FX rate (PLN per USD). Years are whole periods; year 0 is the advance.

Model (see README "Deal calculator" for a worked example):
  * The financier advances A at year 0 and receives an arrangement fee f*A at
    the same time (net outflow A*(1-f)).
  * Interest accrues on the outstanding balance at rate r. Principal is due on
    a straight-line schedule over `repayment_years` (outstanding should fall to
    A*(1 - t/n) by the end of year t). Anything unpaid is carried as arrears;
    unpaid interest is capitalised.
  * What the producer can pay each year is capped:
      - repayment in "tonnes": by the market value of the tonnes delivered to the
        financier (production x (1 - shortfall) x offtake share x price);
      - repayment in "cash": by a share of the producer's total revenue
        (production x (1 - shortfall) x price x cash_debt_service_share).
  * Trading income: the financier buys `offtake share` of actual production for
    `offtake_years` and earns `trading_margin` USD per tonne on all of it
    (including tonnes delivered against the debt, which it sells on).
  * Any balance still outstanding at the end of the offtake term is lost.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class DealInputs:
    advance: float = 20_000_000
    currency: str = "USD"               # "USD" or "PLN"
    fx_pln_per_usd: float = 3.65
    interest_rate: float = 0.10
    arrangement_fee: float = 0.02
    repayment_mode: str = "tonnes"      # "tonnes" or "cash"
    cash_debt_service_share: float = 0.25
    production_tpy: tuple = (60_000,)   # one value = flat; else one value per year
    shortfall: float = 0.0              # 0..0.6 in the UI
    offtake_share: float = 0.5
    offtake_years: int = 5
    repayment_years: int = 4
    base_price_usd_t: float = 250.0
    price_scenario: str = "flat"        # flat | up | down
    price_change_pa: float = 0.05
    trading_margin_usd_t: float = 8.0
    discount_rate: float = 0.12

    @property
    def advance_usd(self) -> float:
        return self.advance / self.fx_pln_per_usd if self.currency.upper() == "PLN" else float(self.advance)


@dataclass
class YearRow:
    year: int
    price: float = 0.0
    production_t: float = 0.0
    offtake_t: float = 0.0
    interest_due: float = 0.0
    interest_paid: float = 0.0
    principal_paid: float = 0.0
    balance_end: float = 0.0
    financing_cf: float = 0.0
    trading_cf: float = 0.0

    @property
    def total_cf(self) -> float:
        return self.financing_cf + self.trading_cf


@dataclass
class DealResult:
    rows: list = field(default_factory=list)
    irr: float | None = None
    moic: float = 0.0
    payback_years: float | None = None
    peak_capital_at_risk: float = 0.0
    npv: float = 0.0
    written_off: float = 0.0
    financing_income: float = 0.0     # interest + fee received
    trading_income: float = 0.0
    net_profit: float = 0.0


def price_path(inp: DealInputs) -> list[float]:
    g = {"flat": 0.0, "up": inp.price_change_pa, "down": -inp.price_change_pa}[inp.price_scenario]
    return [inp.base_price_usd_t * (1 + g) ** t for t in range(inp.offtake_years)]


def production_path(inp: DealInputs) -> list[float]:
    p = list(inp.production_tpy)
    if len(p) == 1:
        p = p * inp.offtake_years
    if len(p) < inp.offtake_years:
        p = p + [p[-1]] * (inp.offtake_years - len(p))
    return [float(x) for x in p[: inp.offtake_years]]


def npv(rate: float, cfs: list[float]) -> float:
    return sum(cf / (1 + rate) ** t for t, cf in enumerate(cfs))


def irr(cfs: list[float], lo: float = -0.99, hi: float = 10.0, tol: float = 1e-10) -> float | None:
    f_lo, f_hi = npv(lo, cfs), npv(hi, cfs)
    if f_lo * f_hi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        f_mid = npv(mid, cfs)
        if abs(f_mid) < tol:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def run_deal(inp: DealInputs) -> DealResult:
    A = inp.advance_usd
    T = int(inp.offtake_years)
    n = max(1, min(int(inp.repayment_years), T))
    fee = A * inp.arrangement_fee
    rows = [YearRow(year=0, balance_end=A, financing_cf=-A + fee)]
    prices, prod = price_path(inp), production_path(inp)
    balance = A
    interest_received = 0.0
    for t in range(1, T + 1):
        price = prices[t - 1]
        actual = prod[t - 1] * (1 - inp.shortfall)
        offtake_t = actual * inp.offtake_share
        if inp.repayment_mode == "tonnes":
            capacity = offtake_t * price
        elif inp.repayment_mode == "cash":
            capacity = actual * price * inp.cash_debt_service_share
        else:
            raise ValueError("repayment_mode must be 'tonnes' or 'cash'")
        interest = balance * inp.interest_rate
        target_outstanding = A * (1 - min(t, n) / n)
        principal_due = max(0.0, balance - target_outstanding)
        due = interest + principal_due
        paid = min(due, max(0.0, capacity))
        interest_paid = min(paid, interest)
        principal_paid = paid - interest_paid
        balance = balance + interest - paid
        interest_received += interest_paid
        rows.append(YearRow(year=t, price=price, production_t=actual, offtake_t=offtake_t,
                            interest_due=interest, interest_paid=interest_paid, principal_paid=principal_paid,
                            balance_end=balance, financing_cf=paid,
                            trading_cf=offtake_t * inp.trading_margin_usd_t))
    cfs = [r.total_cf for r in rows]
    cum, peak, payback = 0.0, 0.0, None
    for i, cf in enumerate(cfs):
        prev = cum
        cum += cf
        peak = max(peak, -cum)
        if payback is None and i > 0 and prev < 0 <= cum:
            payback = (i - 1) + (-prev / cf if cf else 0)
    inflows = sum(cf for cf in cfs[1:] if cf > 0)
    net_out = -cfs[0]
    trading = sum(r.trading_cf for r in rows)
    return DealResult(
        rows=rows, irr=irr(cfs), moic=inflows / net_out if net_out else 0.0, payback_years=payback,
        peak_capital_at_risk=peak, npv=npv(inp.discount_rate, cfs), written_off=max(0.0, balance),
        financing_income=interest_received + fee, trading_income=trading, net_profit=sum(cfs),
    )


def breakeven_shortfall(inp: DealInputs, tol: float = 1e-7) -> float | None:
    """Smallest production shortfall at which the financier's total undiscounted
    cash (financing + trading) turns negative. None if it never does in [0, 1]."""
    f = lambda s: run_deal(replace(inp, shortfall=s)).net_profit  # noqa: E731
    if f(0.0) < 0:
        return 0.0
    if f(1.0) >= 0:
        return None
    lo, hi = 0.0, 1.0
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if f(mid) >= 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def sensitivity(inp: DealInputs, shortfalls=(0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6),
                margins: tuple | None = None) -> dict:
    """IRR for each (shortfall, trading margin) pair. Returns
    {"shortfalls": [...], "margins": [...], "irr": [[...] per shortfall]}."""
    if margins is None:
        m = inp.trading_margin_usd_t
        margins = (0.0, m * 0.5, m, m * 1.5, m * 2)
    grid = [[run_deal(replace(inp, shortfall=s, trading_margin_usd_t=mg)).irr for mg in margins] for s in shortfalls]
    return {"shortfalls": list(shortfalls), "margins": list(margins), "irr": grid}


@dataclass(frozen=True)
class DealPreset:
    key: str
    title: str
    label: str                          # "example": never the terms of a real offer
    note: str
    inputs: DealInputs
    sources: dict                       # field -> {"value", "label", "source_url", "note"}


def deal_presets(cfg: dict) -> dict[str, DealPreset]:
    """The ready-made examples in config/market.yaml, with a label for each number."""
    out = {}
    for key, p in ((cfg.get("market") or {}).get("deal_presets") or {}).items():
        values = {k: tuple(d["value"]) if isinstance(d["value"], list) else d["value"] for k, d in p["inputs"].items()}
        out[key] = DealPreset(key=key, title=p["title"], label=p["label"], note=p["note"], inputs=DealInputs(**values),
                              sources=p["inputs"])
    return out
