"""Every kind of claim the tool knows. THIS IS THE ONE PLACE TO ADD A FIELD.

Add a line to FIELD_SPECS and the AI schema, the prompt, the claim checker, the
lead view, the dashboard and the briefing labels all pick it up. The `claims`
table needs no change. (Scoring points are separate: see config.)

Then bump nothing: the prompt and schema versions are hashes, so documents are
read again automatically. That costs money, so add fields in one go."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FieldSpec:
    name: str
    label: str                       # short label for people
    description: str                 # what the AI is told
    signal: bool = True              # True: an event or need (yes/no). False: a fact about the entity
    # How code reads value_text:
    #   amount    money or tonnes; must contain a number, with a currency or unit
    #   quantity  as amount, and the value is required
    #   country | stage | commodity   turned into a standard name by code
    #   text      kept as written
    value: str = "amount"
    needs_commodity: tuple[str, ...] = ()   # at least one of these must be named; ("*",) means any
    needs_purchase_word: bool = False       # buying must be said, not just a metal named
    within_months: int = 0                  # the claim's date must fall this soon after the document's
    lead_type: str = ""                     # opportunity type it implies: financing | offtake | supply | feedstock


TARGETS = ("chrome", "manganese", "ferroalloys", "coal", "vanadium", "antimony", "magnesium")

FIELD_SPECS = (
    FieldSpec("raising_capital", "Raising capital",
              "Company is raising capital (share issue, bonds, loan, private placement)", lead_type="financing"),
    FieldSpec("funding_gap", "Funding gap stated", "A funding gap or unfunded capex is stated", lead_type="financing"),
    FieldSpec("grant_received", "Grant received", "A grant or public subsidy was awarded (give amount if stated)"),
    FieldSpec("seeking_offtake", "Seeking offtake / trading partner",
              "Company is seeking offtake buyers or a trading/marketing partner", lead_type="offtake"),
    FieldSpec("seeking_feedstock", "Seeking feedstock",
              "Company is seeking feedstock (scrap, black mass, concentrate, waste)"),
    FieldSpec("seeking_investor", "Seeking investor / partner",
              "Company is seeking a strategic investor or partner for equity", lead_type="financing"),
    FieldSpec("buys_target_commodity", "Buys the JV's commodities",
              "Company buys chrome ore/chromite, manganese ore, ferroalloys, coal, vanadium, antimony or magnesium",
              needs_commodity=TARGETS, needs_purchase_word=True, lead_type="supply"),
    FieldSpec("production_within_24m", "Production within 24 months",
              "Production start is stated to be within 24 months of the document date", within_months=24),
    FieldSpec("feasibility_study_completed", "Feasibility study (PFS/DFS) completed",
              "A pre-feasibility (PFS) or definitive/bankable feasibility study (DFS/BFS) has been completed"),
    FieldSpec("offtake_signed", "Offtake already signed",
              "An offtake agreement has already been signed (name the buyer in counterparty)"),
    FieldSpec("existing_debt_or_prepayment", "Existing debt or prepayment",
              "The company already has debt, a prepayment, stream or royalty financing (name the lender in counterparty)"),
    # Recycler and buyer signals (v2 brief)
    FieldSpec("feedstock_secured", "Feedstock secured", "Feedstock supply is already secured by contract or own source"),
    FieldSpec("recovered_product_offtake", "Offtake for recovered products",
              "A sale or offtake of recovered metals or products is agreed (name the buyer in counterparty)", value="text"),
    FieldSpec("development_bank_funding", "Development-bank funding",
              "A loan, guarantee or equity from a public or development bank (EBRD, EIB, BGK, PFR, KUKE...) (name it in counterparty)"),
    FieldSpec("commodity_purchased", "Buys a raw material",
              "Company buys or uses a named metal, mineral, alloy or fuel as an input", value="text",
              needs_commodity=("*",), needs_purchase_word=True, lead_type="supply"),
    FieldSpec("purchase_volume", "Purchase volume", "Tonnes or value of a raw material the company buys", value="quantity",
              needs_commodity=("*",), needs_purchase_word=True, lead_type="supply"),
    FieldSpec("current_supplier", "Current supplier",
              "Who supplies the company with a raw material today (name the supplier in counterparty)", value="text"),
    FieldSpec("tender_issued", "Tender issued", "Company or public body has issued a tender to buy a material or service",
              lead_type="supply"),
    FieldSpec("expansion_plan", "Expansion plan", "A new plant, line or capacity increase is planned or under way"),
    FieldSpec("financing_need", "Financing need", "Company says it needs money for a project or working capital",
              lead_type="financing"),
    FieldSpec("existing_trading_partner", "Existing trading partner",
              "A trader, agent or sales partner already handles the company's sales or supply (name it in counterparty)", value="text"),
    FieldSpec("insolvency_or_restructuring", "Insolvency or restructuring",
              "Company is in bankruptcy, liquidation, restructuring or a lender standstill", value="text"),
    # Facts
    FieldSpec("recovered_product", "Recovered metals", "Metal or product the plant recovers from waste or scrap",
              signal=False, value="commodity"),
    FieldSpec("specification", "Specification", "Quality or grade the buyer asks for", signal=False, value="text"),
    FieldSpec("capacity", "Capacity", "Production or processing capacity", signal=False, value="quantity"),
    FieldSpec("stage", "Stage", "Development stage of the project or plant", signal=False, value="stage"),
    FieldSpec("country", "Country", "Country of the project or operation", signal=False, value="country"),
    FieldSpec("location", "Location", "Town or site", signal=False, value="text"),
    FieldSpec("commodity", "Commodity", "Metal or mineral the entity produces, recovers or will produce",
              signal=False, value="commodity"),
    FieldSpec("feedstock", "Feedstock", "What the plant is fed with", signal=False, value="text"),
    FieldSpec("ticker", "Ticker", "Stock ticker as stated", signal=False, value="text"),
    FieldSpec("exchange", "Exchange", "Stock exchange as stated", signal=False, value="text"),
)

SPECS = {f.name: f for f in FIELD_SPECS}
SIGNALS = {f.name: f.description for f in FIELD_SPECS if f.signal}
SIGNAL_LABELS = {f.name: f.label for f in FIELD_SPECS if f.signal}
FACT_FIELDS = tuple(f.name for f in FIELD_SPECS if not f.signal)
FIELDS = tuple(SPECS)
