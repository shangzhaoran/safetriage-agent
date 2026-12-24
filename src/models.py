from dataclasses import dataclass, field, asdict
import time

@dataclass
class Envelope:
    ok: bool
    data: dict = field(default_factory=dict)
    error_code: str | None = None
    meta: dict = field(default_factory=dict)
    def to_dict(self): return asdict(self)

@dataclass
class Case:
    case_id: str; kind: str; text: str; locale: str = "en-US"
    history_turns: int = 1; expect_tier: str = "L0"
