"""Every kind of claim the tool knows. THIS IS THE ONE PLACE TO ADD A FIELD.

Add a line to FIELD_SPECS and the AI schema, the prompt, the claim checker, the
lead view, the dashboard and the briefing labels all pick it up. The `claims`
table needs no change. (Scoring points are separate: see config.)

Then bump nothing: the prompt and schema versions are hashes, so documents are
read again automatically. That costs money, so add fields in one go."""
from __future__ import annotations

from dataclasses import dataclass, replace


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
    #   text      kept as written; required for a fact, optional for a signal
    value: str = "amount"
    needs_commodity: tuple[str, ...] = ()   # at least one of these must be named; ("*",) means any
    needs_purchase_word: bool = False       # buying must be said, not just a metal named
    within_months: int = 0                  # the claim's date must fall this soon after the document's
    lead_type: str = ""                     # opportunity type it implies: financing | offtake | supply | feedstock
    evidence: str = ""                      # for the AI: what counts, what does not, and which field to use instead
    needs_words: str = ""                   # a word list (field_words in ai.yaml and the packs); none found means review
    states_now: bool = True                 # False: "asserted" can be about a plan, so plan words are no warning
    needs_counterparty: bool = False        # worthless without the other side's name, so review if it is missing


TARGETS = ("chrome", "manganese", "ferroalloys", "coal", "vanadium", "antimony", "magnesium")

FIELD_SPECS = (
    FieldSpec("raising_capital", "Raising capital",
              "Company is raising capital (share issue, bonds, loan, private placement)", lead_type="financing",
              needs_words="raising"),
    FieldSpec("funding_gap", "Funding gap stated", "A funding gap or unfunded capex is stated", lead_type="financing",
              needs_words="gap"),
    FieldSpec("grant_received", "Grant received", "A grant or public subsidy was awarded (give amount if stated)", needs_words="grant",
              evidence="Must not have to be repaid. A public loan is development_bank_funding."),
    FieldSpec("seeking_offtake", "Seeking offtake / trading partner",
              "Company is seeking offtake buyers or a trading/marketing partner", lead_type="offtake"),
    FieldSpec("seeking_feedstock", "Seeking feedstock",
              "Company is seeking feedstock (scrap, black mass, concentrate, waste)"),
    FieldSpec("seeking_investor", "Seeking investor / partner",
              "Company is seeking a strategic investor or partner for equity", lead_type="financing",
              needs_words="investor"),
    FieldSpec("buys_target_commodity", "Buys the JV's commodities",
              "Company buys chrome ore/chromite, manganese ore, ferroalloys, coal, vanadium, antimony or magnesium",
              needs_commodity=TARGETS, needs_purchase_word=True, lead_type="supply"),
    FieldSpec("production_within_24m", "Production within 24 months",
              "Production start is stated to be within 24 months of the document date", within_months=24,
              evidence="Status asserted means the company states this target now. Put the target date in date_text."),
    FieldSpec("feasibility_study_completed", "Feasibility study (PFS/DFS) completed",
              "A pre-feasibility (PFS) or definitive/bankable feasibility study (DFS/BFS) has been completed"),
    FieldSpec("offtake_signed", "Offtake already signed",
              "An offtake agreement has already been signed (name the buyer in counterparty)", needs_words="offtake",
              evidence="Not: a letter of intent, a preliminary agreement or a term sheet."),
    FieldSpec("existing_debt_or_prepayment", "Existing debt or prepayment",
              "The company already has debt, a prepayment, stream or royalty financing (name the lender in counterparty)"),
    # Recycler and buyer signals (v2 brief)
    FieldSpec("feedstock_secured", "Feedstock secured", "The plant already has its feedstock, by contract or from its own source",
              value="text", needs_words="secured",
              evidence="Counts: a signed supply contract, or its own mine, heap or collection network said to feed the plant. "
                       "Not: talks, a letter of intent, or a hope to source it."),
    FieldSpec("recovered_product_offtake", "Offtake for recovered products",
              "A buyer has agreed to take metals or products recovered from waste or scrap", value="text", needs_words="sale",
              evidence="Name the buyer in counterparty_ref if stated. Use offtake_signed instead for mined or primary products. "
                       "Never return both for one contract."),
    FieldSpec("development_bank_funding", "Development-bank funding",
              "A public or development bank, state fund or export credit agency (EBRD, EIB, BGK, PFR, KUKE, EXIM...) has approved or "
              "signed a loan, guarantee or equity", needs_words="public_lender",
              evidence="Name it in counterparty_ref. Use this instead of existing_debt_or_prepayment when the lender is public. "
                       "Not: a non-repayable grant (grant_received), or an application still being assessed (status conditional)."),
    FieldSpec("commodity_purchased", "Buys a raw material",
              "Company buys, or uses as an input, a named metal, mineral, alloy or fuel other than those in buys_target_commodity",
              value="text", needs_commodity=("*",), needs_purchase_word=True, lead_type="supply",
              evidence="Never return both for one purchase."),
    FieldSpec("purchase_volume", "Purchase volume", "Tonnes or value of a raw material the company buys", value="quantity",
              needs_commodity=("*",), needs_purchase_word=True, lead_type="supply",
              evidence="The number must be for buying. Not: output, sales, capacity or a whole country's imports."),
    FieldSpec("current_supplier", "Current supplier", "Who supplies the company with a raw material today", value="text",
              needs_words="supply", needs_counterparty=True,
              evidence="The entity is the buyer; the supplier goes in counterparty_ref. A contract that has run out has status ended. "
                       "Not: suppliers of machines or services."),
    FieldSpec("tender_issued", "Tender issued", "Company or public body has opened a tender to buy a material or service",
              lead_type="supply", needs_words="tender",
              evidence="The entity is the buyer. Not: winning or entering someone else's tender, or selling assets by tender. "
                       "A cancelled or closed tender has status ended."),
    FieldSpec("expansion_plan", "Expansion plan", "The company has announced a new plant, line or capacity increase, or is building one",
              needs_words="expansion",
              evidence="Status asserted means the plan itself is announced, even if building has not begun. "
                       "Not: a general wish to grow, or a plant already running."),
    FieldSpec("financing_need", "Financing need", "Company itself says it needs or is looking for money, for a project or for running costs",
              lead_type="financing", needs_words="need",
              evidence="Use raising_capital instead if a named raise is under way, and funding_gap if a shortfall on a costed project is "
                       "stated. Not: losses or low cash that only suggest a need."),
    FieldSpec("existing_trading_partner", "Existing trading partner",
              "A trader, agent or distributor already handles the company's sales or supply", value="text", needs_words="trading",
              needs_counterparty=True,
              evidence="Name it in counterparty_ref. Not: an ordinary customer or supplier."),
    FieldSpec("insolvency_or_restructuring", "Insolvency or restructuring",
              "Company is in bankruptcy, liquidation, court restructuring or a lender standstill", value="text",
              needs_words="insolvency",
              evidence="The entity is the company in trouble. A petition that no court has decided has status conditional. "
                       "Not: reorganising departments, or another company's insolvency."),
    # Facts
    FieldSpec("recovered_product", "Recovered metals", "Metal or product the plant recovers from waste or scrap",
              signal=False, value="commodity"),
    FieldSpec("specification", "Specification", "Quality or grade the buyer asks for", signal=False, value="text"),
    FieldSpec("capacity", "Capacity", "Production or processing capacity", signal=False, value="quantity"),
    FieldSpec("stage", "Stage", "Development stage of the project or plant", signal=False, value="stage"),
    FieldSpec("country", "Country", "Country of the project or operation", signal=False, value="country"),
    FieldSpec("location", "Location", "Town or site", signal=False, value="text"),
    FieldSpec("commodity", "Commodity", "Metal or mineral the entity mines, makes or will make (if recovered from waste or scrap, use recovered_product)",
              signal=False, value="commodity"),
    FieldSpec("feedstock", "Feedstock", "What the plant is fed with", signal=False, value="text"),
    FieldSpec("ticker", "Ticker", "Stock ticker as stated", signal=False, value="text"),
    FieldSpec("exchange", "Exchange", "Stock exchange as stated", signal=False, value="text"),
)

PLAN_FIELDS = ("funding_gap", "seeking_offtake", "seeking_feedstock", "seeking_investor", "production_within_24m", "tender_issued",
               "expansion_plan", "financing_need", "specification", "stage", "country", "location", "ticker", "exchange")
FIELD_SPECS = tuple(replace(f, states_now=f.name not in PLAN_FIELDS) for f in FIELD_SPECS)

SPECS = {f.name: f for f in FIELD_SPECS}
SIGNALS = {f.name: f.description for f in FIELD_SPECS if f.signal}
SIGNAL_LABELS = {f.name: f.label for f in FIELD_SPECS if f.signal}
FACT_FIELDS = tuple(f.name for f in FIELD_SPECS if not f.signal)
FIELDS = tuple(SPECS)
