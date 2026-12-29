"""Netback for South African chrome ore or foundry chromite sand, sold in Silesia.

Pure arithmetic: no database, no network. Prices are per tonne. The sea leg is
in USD, the European leg in EUR, and results are in EUR per tonne delivered.
fx_usd_per_eur is USD for one EUR. VAT is left out.

Per tonne shipped:
  export tax  = FOB x export_tax_pct
  insurance   = (FOB + export tax + freight) x insurance_pct
  CIF         = FOB + export tax + freight + insurance               (USD)
  CIF EUR     = CIF / fx
  duty        = CIF EUR x duty_pct
  finance     = (CIF EUR + duty) x annual rate x days / 365
  cost        = CIF EUR + duty + port + processing + inland + finance
Per tonne delivered:
  losses      = cost / (1 - loss_pct) - cost       (tonnes lost still cost money)
  delivered   = cost + losses
Margin = rival price delivered - our delivered price. Percentages are fractions
(0.05 is 5%)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, fields, replace

PRODUCTS = ("chrome ore", "foundry chromite sand")
PORTS = ("Gdańsk", "Gdynia", "Świnoujście")

# name: (label, unit)
INPUTS = {
    "fob_usd_t": ("FOB price, South African port", "USD/t"),
    "export_tax_pct": ("South African export tax", "fraction of FOB"),
    "ocean_freight_usd_t": ("Ocean freight to the Polish port", "USD/t"),
    "insurance_pct": ("Cargo insurance", "fraction of FOB + tax + freight"),
    "duty_pct": ("EU customs duty", "fraction of CIF"),
    "port_costs_eur_t": ("Port, handling and customs clearance", "EUR/t"),
    "processing_eur_t": ("Drying, sizing and bagging in the EU", "EUR/t"),
    "inland_eur_t": ("Rail or truck, port to Silesia", "EUR/t"),
    "finance_rate_pa": ("Cost of money", "fraction a year"),
    "finance_days": ("Days from paying to being paid", "days"),
    "loss_pct": ("Losses in handling", "fraction of tonnes shipped"),
    "fx_usd_per_eur": ("Exchange rate", "USD per EUR"),
    "hub_price_eur_t": ("German and Dutch hub price", "EUR/t"),
    "hub_delivery_eur_t": ("Extra delivery cost, hub to Silesia", "EUR/t"),
    "other_delivery_eur_t": ("Extra delivery cost, other origins", "EUR/t"),
}


@dataclass(frozen=True)
class NetbackInputs:
    """All numbers must be given: use netback_inputs(cfg) for the labelled defaults.
    other_origins is ((country, EUR/t), ...). provenance says where each default came from."""
    fob_usd_t: float
    ocean_freight_usd_t: float
    insurance_pct: float
    port_costs_eur_t: float
    inland_eur_t: float
    fx_usd_per_eur: float
    hub_price_eur_t: float
    hub_delivery_eur_t: float = 0.0
    other_delivery_eur_t: float = 0.0
    export_tax_pct: float = 0.0
    duty_pct: float = 0.0
    processing_eur_t: float = 0.0
    finance_rate_pa: float = 0.0
    finance_days: float = 0.0
    loss_pct: float = 0.0
    other_origins: tuple = ()
    product: str = PRODUCTS[0]
    port: str = PORTS[0]
    provenance: dict = field(default_factory=dict, compare=False, repr=False)


@dataclass(frozen=True)
class NetbackResult:
    product: str
    port: str
    lines: list             # the build-up: {"key", "label", "eur_t", "usd_t"}; adds up to delivered
    cif_usd_t: float
    delivered_eur_t: float
    delivered_usd_t: float
    comparisons: list       # hub first, then other origins
    sensitivity: list
    inputs: list            # each input with unit, label, source and note
    warnings: list


def _check(i: NetbackInputs) -> None:
    def number(name, v):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"{name} must be a number, not {v!r}")

    for name, (label, _) in INPUTS.items():
        v = getattr(i, name)
        number(name, v)
        if v < 0:
            raise ValueError(f"{name} ({label}) cannot be negative")
    if i.fx_usd_per_eur == 0:
        raise ValueError("fx_usd_per_eur must be above zero")
    if i.loss_pct >= 1:
        raise ValueError("loss_pct must be below 1 (0.01 is 1%)")
    for name in ("insurance_pct", "duty_pct", "export_tax_pct", "finance_rate_pa"):
        if getattr(i, name) > 1:
            raise ValueError(f"{name} is a fraction: write 5% as 0.05")
    for origin, price in i.other_origins:
        number(f"price for {origin}", price)
        if price < 0:
            raise ValueError(f"price for {origin} cannot be negative")
    if i.product not in PRODUCTS:
        raise ValueError(f"product must be one of: {', '.join(PRODUCTS)}")
    if i.port not in PORTS:
        raise ValueError(f"port must be one of: {', '.join(PORTS)}")


def _build_up(i: NetbackInputs) -> tuple[list[tuple[str, float]], float, float]:
    """(lines in EUR/t, CIF in USD/t, delivered in EUR/t)."""
    fx = i.fx_usd_per_eur
    tax = i.fob_usd_t * i.export_tax_pct
    insurance = (i.fob_usd_t + tax + i.ocean_freight_usd_t) * i.insurance_pct
    cif = i.fob_usd_t + tax + i.ocean_freight_usd_t + insurance
    duty = cif / fx * i.duty_pct
    finance = (cif / fx + duty) * i.finance_rate_pa * i.finance_days / 365
    cost = cif / fx + duty + i.port_costs_eur_t + i.processing_eur_t + i.inland_eur_t + finance
    delivered = cost / (1 - i.loss_pct)
    return [("FOB price", i.fob_usd_t / fx), ("Export tax", tax / fx), ("Ocean freight", i.ocean_freight_usd_t / fx),
            ("Insurance", insurance / fx), ("EU duty", duty), ("Port and clearance", i.port_costs_eur_t),
            ("Drying, sizing, bagging", i.processing_eur_t), ("Rail or truck to Silesia", i.inland_eur_t),
            ("Finance", finance), ("Losses", delivered - cost)], cif, delivered


def delivered_price(i: NetbackInputs) -> float:
    """Our price delivered to Silesia, EUR per tonne delivered."""
    _check(i)
    return _build_up(i)[2]


def break_even_fob(i: NetbackInputs, rival_delivered_eur_t: float) -> float:
    """The FOB (USD/t) at which our delivered price equals the rival's. Below zero
    means the other costs alone are already above the rival's price."""
    _check(i)
    at_zero = _build_up(replace(i, fob_usd_t=0.0))[2]
    per_usd = _build_up(replace(i, fob_usd_t=1.0))[2] - at_zero       # delivered is a straight line in FOB
    return (rival_delivered_eur_t - at_zero) / per_usd


def _hub_delivered(i: NetbackInputs) -> float:
    return i.hub_price_eur_t + i.hub_delivery_eur_t


def _compare(i: NetbackInputs, name: str, kind: str, rival: float, ours: float) -> dict:
    fob = break_even_fob(i, rival)
    return {"against": name, "kind": kind, "rival_delivered_eur_t": rival, "our_delivered_eur_t": ours,
            "margin_eur_t": rival - ours, "margin_usd_t": (rival - ours) * i.fx_usd_per_eur,
            "margin_pct_of_rival": 100 * (rival - ours) / rival if rival else None,
            "break_even_fob_usd_t": fob, "break_even_possible": fob >= 0}


def sensitivity_table(i: NetbackInputs, steps: dict | None = None, change: float = 0.10) -> list[dict]:
    """Change one input at a time, down and up, and see the margin against the hub.

    Most inputs move by `change` (10%). `steps` gives a fixed step instead, needed
    for inputs that start at zero, such as duty. Nothing goes below zero."""
    if not 0 < change <= 1:
        raise ValueError("change must be above 0 and at most 1")
    _check(i)
    steps, out = steps or {}, []
    base = _hub_delivered(i) - _build_up(i)[2]
    for name, (label, unit) in INPUTS.items():
        if name == "other_delivery_eur_t":          # no effect on the hub margin
            continue
        now = getattr(i, name)
        step = float(steps.get(name, now * change))
        if step <= 0:
            continue
        cells = {}
        for side, value in (("low", max(0.0, now - step)), ("high", now + step)):
            j = replace(i, **{name: value})
            try:
                _check(j)
            except ValueError:                      # for example losses of 100%
                cells[side] = (value, None)
                continue
            cells[side] = (value, _hub_delivered(j) - _build_up(j)[2])
        margins = [m for _, m in cells.values() if m is not None]
        out.append({"input": name, "label": label, "unit": unit, "now": now, "low_value": cells["low"][0],
                    "high_value": cells["high"][0], "margin_now_eur_t": base, "margin_at_low_eur_t": cells["low"][1],
                    "margin_at_high_eur_t": cells["high"][1],
                    "swing_eur_t": max([*margins, base]) - min([*margins, base])})
    return sorted(out, key=lambda r: -r["swing_eur_t"])


def _describe(name: str, unit: str, value, given: dict | None) -> dict:
    """Say where a number came from. A number the user changed loses its source."""
    row = {"unit": unit, "value": value, "label": "your input", "source_name": "", "source_url": "", "as_of": "", "note": ""}
    if given and given.get("value") == value:
        row.update(label=given.get("label") or "illustrative", source_name=given.get("source_name", ""),
                   source_url=given.get("source_url", ""), as_of=str(given.get("as_of", "")), note=given.get("note", ""))
    return {"input": name, **row}


def netback(inputs: NetbackInputs, *, steps: dict | None = None, change: float = 0.10) -> NetbackResult:
    _check(inputs)
    i, fx = inputs, inputs.fx_usd_per_eur
    lines, cif, ours = _build_up(i)
    comparisons = [_compare(i, "German and Dutch hubs", "hub", _hub_delivered(i), ours)]
    comparisons += [_compare(i, name, "other origin", price + i.other_delivery_eur_t, ours) for name, price in i.other_origins]
    described = [dict(_describe(k, unit, getattr(i, k), i.provenance.get(k)), name=label) for k, (label, unit) in INPUTS.items()]
    described += [dict(_describe(f"other_origins.{n}", "EUR/t", p, i.provenance.get(f"other_origins.{n}")), name=f"{n}, price")
                  for n, p in i.other_origins]
    warnings = list(i.provenance.get("warnings") or [])
    made_up = [d["name"] for d in described if d["label"].startswith("illustrative")]
    if made_up:
        warnings.insert(0, f"{len(made_up)} inputs are illustrative, not quotes. Replace them before using the margin: "
                        + ", ".join(made_up) + ".")
    return NetbackResult(
        product=i.product, port=i.port,
        lines=[{"label": n, "eur_t": v, "usd_t": v * fx} for n, v in lines],
        cif_usd_t=cif, delivered_eur_t=ours, delivered_usd_t=ours * fx, comparisons=comparisons,
        sensitivity=sensitivity_table(i, steps if steps is not None else i.provenance.get("steps"), change),
        inputs=described, warnings=warnings)


def netback_inputs(cfg: dict | None = None, *, product: str = PRODUCTS[0], port: str = PORTS[0], **changes) -> NetbackInputs:
    """The defaults from config/market.yaml, with any changes on top."""
    if cfg is None:
        from ..config import load_config

        cfg = load_config()
    s = cfg["market"]["netback"]
    if product not in PRODUCTS:
        raise ValueError(f"product must be one of: {', '.join(PRODUCTS)}")
    if port not in PORTS:
        raise ValueError(f"port must be one of: {', '.join(PORTS)}")
    known = {f.name for f in fields(NetbackInputs)} - {"provenance", "product", "port"}
    unknown = set(changes) - known
    if unknown:
        raise ValueError(f"unknown input: {', '.join(sorted(unknown))}. Known: {', '.join(sorted(known))}")
    given = {**s["inputs"], **((s.get("by_product") or {}).get(product) or {}), **((s.get("by_port") or {}).get(port) or {})}
    others = s.get("other_origins") or {}
    provenance = {**given, **{f"other_origins.{n}": d for n, d in others.items()},
                  "warnings": s.get("warnings") or [], "steps": s.get("sensitivity_steps") or {}}
    values = {k: d["value"] for k, d in given.items()}
    values["other_origins"] = tuple((n, d["value"]) for n, d in others.items())
    values.update(changes)
    return NetbackInputs(product=product, port=port, provenance=provenance, **values)
