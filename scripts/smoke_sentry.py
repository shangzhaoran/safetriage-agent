"""DSN smoke test: 1 tool span + 1 chat span + before_send + flush.
Usage: SENTRY_DSN=... .venv/bin/python scripts/smoke_sentry.py
Then check Sentry Explore -> Agents / Traces for invoke_agent SafeTriage."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src import telemetry
ok = telemetry.init_sentry()
print("sentry enabled:", ok)
with telemetry.span("invoke_agent SafeTriage", "gen_ai.invoke_agent") as root:
    with telemetry.span("execute_tool redact_pii", "gen_ai.execute_tool",
                        {"gen_ai.tool.name": "redact_pii"}) as s:
        s.set_attribute("tool.rules_evaluated", 4)
    with telemetry.span("chat safetriage-stub-1", "gen_ai.chat",
                        {"gen_ai.provider.name": "local-stub",
                         "gen_ai.request.model": "safetriage-stub-1"}) as s:
        s.set_attribute("gen_ai.usage.input_tokens", 42)
        s.set_attribute("gen_ai.usage.output_tokens", 17)
telemetry.flush()
print("flushed")
