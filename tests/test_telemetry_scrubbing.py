import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.telemetry import before_send
def test_scrub():
    ev = {"spans": [{"data": {"raw_text": "555-0142", "note": "call 555-0142"}}]}
    out = str(before_send(ev, None))
    assert "555-0142" not in out and "SCRUBBED" in out

def test_chat_span_carries_usage_attributes(monkeypatch):
    """Regression: Agents panel showed tokens as 'no value' because the
    session chat span never set gen_ai.usage.* attributes."""
    import contextlib, json, os
    monkeypatch.setenv("SAFETRIAGE_FORCE_STUB", "1")
    from src import telemetry
    captured = []
    class FakeSpan:
        def __init__(self, name, op, attrs):
            self.op, self.attrs = op, dict(attrs or {})
        def set_attribute(self, k, v): self.attrs[k] = v
        def set_status(self, *a, **k): pass
    @contextlib.contextmanager
    def fake_span(name, op, attributes=None):
        s = FakeSpan(name, op, attributes); captured.append(s); yield s
    monkeypatch.setattr(telemetry, "span", fake_span)
    from src.session_agent import run_session
    root = pathlib.Path(__file__).parent.parent
    case = json.loads((root / "data/dev_cases.json").read_text())[0]
    r = run_session(case, "v2", "run-test-usage", provider="gemini")
    chats = [s for s in captured if s.op == "gen_ai.chat"]
    assert chats and all(
        s.attrs.get("gen_ai.usage.input_tokens") is not None
        and s.attrs.get("gen_ai.usage.output_tokens") is not None
        for s in chats)
    roots = [s for s in captured if s.op == "gen_ai.invoke_agent"]
    assert roots[0].attrs["gen_ai.usage.input_tokens"] == r["input_tokens"]
