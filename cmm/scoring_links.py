"""Who is connected to the company behind an opportunity, by recorded links only.

A claim about another company is never the lead's own fact. It is used only if
entity_links joins the two companies, and it always carries that company's name."""
from __future__ import annotations

import re

from . import store

OWN = "own"
PROJECT = "project"          # a project and the company that operates it: treated as one
PARENT, SUBSIDIARY, PARTNER, OTHER = "parent", "subsidiary", "partner", "other"
_ROLE_WORDS = {PARENT: "its parent", SUBSIDIARY: "its subsidiary", PARTNER: "its partner or host", OTHER: "not linked to this company"}


def related(con, entity_id: str) -> dict[str, tuple[str, str]]:
    """{entity id: (role, words)}. Upwards to owners, downwards to subsidiaries and
    projects, and to direct partners and their owners. Never sideways: a sister
    company, or a rival that is only mentioned, is not included."""
    links = [dict(r) for r in con.execute("SELECT from_id, to_id, relation FROM entity_links")]
    out = {entity_id: (OWN, "")}

    def put(i, role, words) -> bool:
        if i in out:
            return False
        out[i] = (role, words)
        return True

    def up(i, role, words, operator_words=None):
        for l in links:
            if l["to_id"] == i and l["relation"] in ("parent_of", "owns_share", "operates"):
                operates = l["relation"] == "operates" and operator_words
                if put(l["from_id"], PROJECT if operates else role, operator_words if operates else words):
                    up(l["from_id"], role, words)

    def down(i):
        for l in links:
            if l["from_id"] == i and l["relation"] in ("parent_of", "owns_share", "operates"):
                project = l["relation"] == "operates" and i == entity_id
                if put(l["to_id"], PROJECT if project else SUBSIDIARY, "its project or site" if project else _ROLE_WORDS[SUBSIDIARY]):
                    down(l["to_id"])

    up(entity_id, PARENT, _ROLE_WORDS[PARENT], "the company that runs the project")
    down(entity_id)
    for base in [i for i, (role, _) in out.items() if role in (OWN, PROJECT)]:
        for l in links:
            if l["relation"] == "partner_of" and base in (l["from_id"], l["to_id"]):
                other = l["to_id"] if l["from_id"] == base else l["from_id"]
                if put(other, PARTNER, _ROLE_WORDS[PARTNER]):
                    up(other, PARTNER, "the parent of its partner or host")
    return out


def words_for(role_words: str) -> str:
    return role_words or _ROLE_WORDS[OTHER]


def _register(e: dict) -> str:
    return f"KRS {e['krs']}" if e.get("krs") else f"register checked {e['checked_at']}" if e.get("checked_at") else "register entry on file"


def identity(con, entity: dict, claims: list[dict]) -> tuple[bool, str]:
    """(confirmed, one sentence). A project is as well identified as the company
    that runs it. A parent's identity never stands in for a missing operator."""
    name = entity.get("legal_name", "This company")
    if entity.get("identity_status") == "confirmed":
        return True, f"{name} is confirmed in the register ({_register(entity)})."
    if entity.get("identity_status") == "rejected":
        return False, f"The recorded identity of {name} was rejected."
    if entity.get("kind") == "other":
        return False, f"{name}: this is not a company, so there is nobody to confirm."

    def linked(i, *relations):
        return [store.get_entity(con, l["from_id"]) for l in store.list_links(con, i) if l["to_id"] == i and l["relation"] in relations]

    def filing(e) -> str:
        c = next((c for c in claims if c["entity_id"] == e["id"] and c["evidence_level"] == "register_filing" and c["label"] == "stated"), None)
        return c["source_name"] if c else ""

    missing = name
    if entity.get("kind") in ("project", "site"):
        operators = [e for e in linked(entity["id"], "operates") if e]
        owners = [e for e in linked(entity["id"], "parent_of", "owns_share") if e]
        for e in operators + ([] if operators else owners):
            if e["identity_status"] == "confirmed":
                return True, f"{name} is a project of {e['legal_name']}, which is confirmed in the register ({_register(e)})."
            if e["identity_status"] != "rejected" and not operators and filing(e):
                return True, f"{name} is a project of {e['legal_name']}, which is identified by its own filing ({filing(e)})."
        if not operators and not owners:
            return False, f"{name}: no company is recorded as running this project."
        first = (operators or owners)[0]
        missing = f"{first['legal_name']}, which runs {name},"
        parents = [e for e in linked(first["id"], "parent_of", "owns_share") if e]
    else:
        parents = [e for e in linked(entity["id"], "parent_of", "owns_share") if e]
    text = f"{missing} has no confirmed register number."
    for p in parents:
        how = _register(p) if p["identity_status"] == "confirmed" else filing(p)
        if how:
            text += f" Its parent, {p['legal_name']}, is identified ({how}), but that does not confirm the company itself."
            break
    return False, text


def trouble_kind(claim: dict, kinds: dict) -> str:
    """bankruptcy | court_restructuring | debt_extension | unclear. Words of more
    than one kind that do not fit together are unclear, and a person must look."""
    if claim["value_normalised"] in kinds:
        return claim["value_normalised"]
    text = " ".join(claim[k] or "" for k in ("statement", "quote_english", "value_text")).lower()
    found = [k for k, v in kinds.items() if any(re.search(rf"\b{re.escape(w)}", text) for w in v["words"])]
    if "debt_extension" in found and len(found) > 1:
        return "unclear"
    return found[0] if found else "unclear"
