"""MOCKED AI. Nothing here talks to the API: replies are written by hand, so
these tests check our handling of replies, not the quality of any model."""
import copy
import json
import types

import anthropic

from cmm import ai, db, extractor
from cmm.config import load_config


def usage(inp=1000, out=500, **kw):
    return types.SimpleNamespace(input_tokens=inp, output_tokens=out, **kw)


def reply(data=None, stop="end_turn", text=None, model="claude-sonnet-5-5", use=None):
    body = text if text is not None else json.dumps(data if data is not None else empty())
    return types.SimpleNamespace(stop_reason=stop, usage=use or usage(), model=model, _request_id="req_mock",
                                 content=[types.SimpleNamespace(type="text", text=body)])


def empty():
    return {"entities": [], "claims": [], "document_flags": []}


def entity(name, ref="e1", basic=None, **kw):
    return {"ref": ref, "name_as_written": name, "name_nominative": basic or name, "kind": "company", "krs": "", "nip": "", **kw}


def claim(field, ids, key, ref="e1", status="asserted", **kw):
    return {"entity_ref": ref, "field": field, "status": status, "sentence_ids": ids, "key_phrase": key, "value_text": "",
            "commodity_text": "", "counterparty_ref": "", "date_text": "", "english": "", **kw}


def payload(entities, claims, flags=()):
    return {"entities": entities, "claims": claims, "document_flags": list(flags)}


def triage(relevant="yes", kind="financing", reason="company_event", ids=(1,), injection=False, **kw):
    return reply({"relevant": relevant, "opportunity_type": kind, "reason_code": reason, "sentence_ids": list(ids),
                  "injection_suspected": injection}, model="claude-haiku-5-5", **{"use": usage(100, 10), **kw})


def not_relevant():
    return triage("no", "none", "off_topic", ())


def support(verdict="yes", **kw):
    return reply({"supported": verdict}, model="claude-haiku-5-5", **{"use": usage(100, 10), **kw})


def tier_of(kw):
    keys = kw["output_config"]["format"]["schema"]["properties"]
    return "triage" if "relevant" in keys else "support" if "supported" in keys else "final" if "verdict" in keys else "extract"


class Client:
    """Hands out scripted replies in order, then empty ones. Exceptions are raised.
    `requests` holds the extraction (and final check) requests. The two small steps have their own
    scripts, `triage` and `support`, answer "yes" by default, and are kept in `small[tier]`."""

    def __init__(self, *script, triage=(), support=()):
        self.script, self.requests, self.streamed = list(script), [], 0
        self.small_script = {"triage": list(triage), "support": list(support)}
        self.small = {"triage": [], "support": []}
        self.messages = self
        self.beta = types.SimpleNamespace(messages=self)

    def create(self, **kw):
        tier = tier_of(kw)
        if tier in self.small:
            self.small[tier].append(copy.deepcopy(kw))
            script = self.small_script[tier]
            r = script.pop(0) if script else {"triage": triage, "support": support}[tier]()
        else:
            self.requests.append(copy.deepcopy(kw))
            r = self.script.pop(0) if self.script else reply()
        if isinstance(r, BaseException):
            raise r
        return r(kw) if callable(r) else r

    def stream(self, **kw):
        self.streamed += 1
        outer = self

        class S:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def get_final_message(self):
                return outer.create(**kw)
        return S()


def api_error(status=None):
    import httpx2

    req = httpx2.Request("POST", "https://example.invalid")
    if status is None:
        return anthropic.APIConnectionError(request=req)
    cls = {400: anthropic.BadRequestError, 401: anthropic.AuthenticationError, 429: anthropic.RateLimitError}[status]
    return cls("mocked error", response=httpx2.Response(status, request=req), body=None)


def config(**ai_settings):
    cfg = copy.deepcopy(load_config())
    cfg["ai"].update(ai_settings)
    return cfg


def database(tmp_path, *texts, lang="en", name="t.sqlite", **doc):
    con = db.connect(str(tmp_path / name))
    for i, t in enumerate(texts):
        add_document(con, t, i, lang=lang, **doc)
    con.execute("INSERT INTO runs(id, started_at, dry_run) VALUES (1, ?, 0)", (db.now(),))
    con.commit()
    return con


def add_document(con, text, i=0, **doc):
    import hashlib

    d = {"url": f"https://example.invalid/{i}", "source": "test", "source_type": "news", "title": "t", "published": "2026-06-01",
         "lang": "en", **doc}
    out = db.upsert_document(con, text=text, sha256=hashlib.sha256(text.encode()).hexdigest(), **d)
    con.execute("UPDATE documents SET prefilter_pass=1")
    con.commit()
    return out


def use(monkeypatch, client):
    monkeypatch.setattr(ai, "make_client", lambda key: client)
    monkeypatch.setattr(extractor, "api_key", lambda: "mock-key")
    return client


def run(con, cfg=None, watchlist=(), **kw):
    return extractor.extract_pending(con, 1, list(watchlist), cfg=cfg or config(), log=lambda *_: None, **kw)
