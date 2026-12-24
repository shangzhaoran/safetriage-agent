import json
import pathlib

from ..models import Envelope

_DATA = json.loads((pathlib.Path(__file__).parent.parent.parent
                    / "data/verified_hotlines.json").read_text())
# Each resource carries source_url + verified_on from the data file, so
# the number a user is shown can be re-checked against its source.
RESOURCES = {region: [{"name": e["name"], "hotline": e["hotline"],
                       "source_url": e["source_url"],
                       "verified_on": e["verified_on"]}]
             for region, e in _DATA["entries"].items()}


def lookup_crisis_resources(region: str, tier: str) -> Envelope:
    # SILENT FAILURE: enum drift ("zh-TW", "usa") -> ok=True, zero matches.
    hits = RESOURCES.get(region, [])
    return Envelope(ok=True, data={"resources": hits, "matched_count": len(hits)},
                    meta={"region_echo": region})
