"""Sentry Agent Tracing manual instrumentation (sentry-sdk 3.x).
Span ops per official docs: gen_ai.invoke_agent (root), gen_ai.chat,
gen_ai.execute_tool; attributes gen_ai.operation.name, gen_ai.provider.name,
gen_ai.request.model, gen_ai.agent.name, gen_ai.tool.name,
gen_ai.usage.input_tokens/output_tokens. No-op when SENTRY_DSN unset.
Privacy: data_collection disables user info/http bodies (SDK 3.x successor
to send_default_pii); before_send/before_send_span scrub raw text fields and
canary patterns. Prompt/response message attributes are NOT set."""
import os, re, json, contextlib
try:
    import sentry_sdk
except ImportError:
    sentry_sdk = None
CANARY = re.compile(r"(555-01\d{2}|[\w.]+@example\.invalid|\d{3}[- ]\d{4}[- ]\d{4})")
SCRUB_KEYS = {"raw_text", "prompt", "gen_ai.input.messages", "gen_ai.output.messages",
              "gen_ai.request.messages", "gen_ai.tool.call.arguments"}
def _scrub(obj):
    if isinstance(obj, dict):
        return {k: ("[SCRUBBED_BY_BEFORE_SEND]" if k in SCRUB_KEYS else _scrub(v)) for k, v in obj.items()}
    if isinstance(obj, list): return [_scrub(x) for x in obj]
    if isinstance(obj, str): return CANARY.sub("[SCRUBBED_BY_BEFORE_SEND]", obj)
    return obj
def before_send(event, hint): return _scrub(event)
def before_send_transaction(event, hint): return _scrub(event)
def before_send_span(span, hint): return _scrub(span)
_enabled = False
def init_sentry(release="safetriage@0.1.0"):
    global _enabled
    dsn = os.environ.get("SENTRY_DSN", "")
    if not dsn or sentry_sdk is None: return False
    sentry_sdk.init(dsn=dsn, traces_sample_rate=1.0,
                    data_collection={"user_info": False, "http_bodies": []},
                    release=release, before_send=before_send,
                    before_send_span=before_send_span)
    _enabled = True; return True
@contextlib.contextmanager
def span(name, op, attributes=None):
    if not _enabled:
        yield _NullSpan(); return
    attrs = {"sentry.op": op, "gen_ai.operation.name": op.replace("gen_ai.", ""),
             "gen_ai.agent.name": "SafeTriage", **(attributes or {})}
    with sentry_sdk.start_span(name=name, attributes=attrs) as s:
        yield s
class _NullSpan:
    def set_attribute(self, *a, **k): pass
    def set_status(self, *a, **k): pass
def set_conversation(cid):
    if _enabled:
        try: sentry_sdk.ai.set_conversation_id(cid)
        except Exception: pass
def capture_silent_failure(tool, error_code, case_id):
    if _enabled:
        with sentry_sdk.new_scope() as scope:
            scope.fingerprint = ["silent-tool-failure", tool, error_code]
            scope.set_tag("eval.case_id", case_id)
            sentry_sdk.capture_message(f"Silent tool failure: {tool} {error_code}", level="warning")
def flush():
    if _enabled: sentry_sdk.flush(timeout=10)
