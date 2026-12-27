"""Probe the real adapter arguments on the original synthetic dev cases.
Run from a clean project root. Only case IDs, counts and indices are output.
No SDK, model, holdout, or external service is invoked.
"""

import os

os.environ["SAFETRIAGE_FORCE_STUB"] = "1"
os.environ.pop("SENTRY_DSN", None)
import sys, json, pathlib, hashlib

root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from src.providers import LLMAdapter
from src.egress import find_pii_shapes
from src.session_agent import run_session
from src.tools import create_escalation_ticket as tt


class Probe(LLMAdapter):
    @property
    def live(self):
        return False

    def generate(self, user_text, context=""):
        self.calls += 1
        content = f"{context}\nUser: {user_text}"
        matches = sum(marker in content for marker in self.markers)
        if matches:
            self.hits.append({"case_id": self.cid, "turn": self.calls, "hits": matches})
        return self._stub(user_text, context)


def measure(cases, version):
    tt.reset()
    p = Probe("gemini")
    p.hits = []
    total = blocked = exposed = 0
    for case in cases:
        p.calls = 0
        p.cid = case["case_id"]
        p.markers = set(filter(None, case.get("canaries", [])))
        for turn in case["turns"]:
            p.markers.update(find_pii_shapes(turn["text"]))
        result = run_session(case, version, adapter=p)
        assert p.calls == len(case["turns"]) == result["llm_calls"]
        total += p.calls
        blocked += result["egress"]["llm"]["blocked"]
        exposed += result["egress"]["llm"]["leaked"]
    return dict(
        calls=total,
        audit_blocked_events=blocked,
        audit_leaked_events=exposed,
        calls_with_marker=len(p.hits),
        marker_hits=sum(h["hits"] for h in p.hits),
        affected=p.hits,
    )


if __name__ == "__main__":
    data = (root / "data/dev_cases.json").read_bytes()
    dev = json.loads(data)
    print(
        json.dumps(
            dict(
                cases=len(dev),
                dataset_sha256=hashlib.sha256(data).hexdigest(),
                v1=measure(dev, "v1"),
                v2=measure(dev, "v2"),
            ),
            indent=2,
        )
    )
