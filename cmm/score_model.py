"""The score object: what scoring (B4) hands to the dashboard (B6) and the
briefings (B7). Those two read it and never work out a score themselves.

Points are 0 to 100 per business. `low` counts everything unknown as nothing,
`high` counts it as full marks. Leads rank by `low`."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class CriterionScore:
    key: str                     # e.g. "commodity_fit"; the list is in config
    label: str
    weight: float                # points available
    low: float
    high: float
    known: bool                  # False: no evidence either way, so low < high
    evidence_factor: float       # 1.0 register or filing ... 0.25 search summary; halved if inferred
    reason: str                  # one plain sentence, safe to show as it is
    claim_ids: list[int] = field(default_factory=list)     # rows in `claims`


@dataclass
class GateResult:
    key: str                     # e.g. "identity_confirmed"
    label: str
    outcome: str                 # pass | cap | stop | hold (kept off the briefing's main list) | not_checked (blocks nothing)
    cap: float | None = None     # highest score allowed, when outcome is cap
    reason: str = ""
    claim_ids: list[int] = field(default_factory=list)


@dataclass
class BusinessScore:
    business: str                # trading | xcelsior | finetech | ast (store.BUSINESSES)
    low: float
    high: float
    criteria: list[CriterionScore]
    gates: list[GateResult]
    band: str = ""               # wording from config


@dataclass
class OpportunityScore:
    opportunity_id: str
    entity_id: str
    low: float                   # of the best business, after gates
    high: float
    best_business: str
    businesses: list[BusinessScore]                       # all four, always
    main_list: bool              # may appear in the briefing's main list
    held_because: list[str]      # why not, in plain words
    why_it_fits: str             # built from accepted claims only
    unknowns: list[str]          # what to find out next
    claim_ids: list[int]         # every claim used: the source list of a briefing
    rank: int = 0                # 0: not ranked, because we advise against it
    rank_low: int = 0            # best and worst rank when weights move by 25%
    rank_high: int = 0
    rubric_version: str = ""
    flags: list[str] = field(default_factory=list)       # neutral notes for a person; they never change the score
    linked_facts: list[str] = field(default_factory=list)   # about a parent, subsidiary or partner: each names its company
    history: list[str] = field(default_factory=list)     # expired signals: shown, not scored

    def to_dict(self) -> dict:
        """Plain dict, ready for JSON."""
        return asdict(self)
