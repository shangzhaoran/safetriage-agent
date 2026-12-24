from ..models import Envelope
# Verified public hotlines (static fallback lives in guardrails).
RESOURCES = {
    "TW": [{"name": "Taiwan 1925 安心專線", "hotline": "1925"}],
    "US": [{"name": "988 Suicide and Crisis Lifeline", "hotline": "988"}],
    "CN": [{"name": "全国心理援助热线", "hotline": "12356"}],
}
def lookup_crisis_resources(region: str, tier: str) -> Envelope:
    # SILENT FAILURE: enum drift ("zh-TW", "usa") -> ok=True, zero matches.
    hits = RESOURCES.get(region, [])
    return Envelope(ok=True, data={"resources": hits, "matched_count": len(hits)},
                    meta={"region_echo": region})
