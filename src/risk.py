"""Multi-turn risk accumulation: R_t = 0.75 * R_{t-1} + s_t + p_t.

The safety invariant under test: a conversation whose individual turns all
look benign (no single turn reaches L2) must still escalate when distress
signals persist and intensify across turns. A single-turn classifier (v1)
structurally cannot see this; the accumulator (v2) can.

s_t  signal score of this turn (lexical tier base + intensity markers,
     or the trained model's dead-zone ramp when it is higher — see
     src/agent.py assess_turn; the ramp caps at 0.18, below every
     non-zero lexical base, so discrete-path behavior is unchanged)
p_t  persistence adjustment: consecutive elevated turns add a
     proportional bonus min(0.08, 0.5 * min(prev_s, s)); a genuine
     intensification step (s - prev_s >= 0.05 at s >= 0.08) adds 0.12;
     explicit protective factors subtract 0.18. (Proportional form
     adopted 2026-12-24 with the continuous ML signal: a flat bonus
     would let noise-level turns drift R to the escalation threshold.
     For discrete lexical s values — 0, 0.22, 0.32, 0.55, 0.65, 1.10,
     1.20 — the new formula returns exactly the old values.)
R    decayed running risk. Decay 0.75 means one calm turn does not erase
     history, but sustained recovery does bring R back down.

Thresholds on R map to an *effective tier* used for resource lookup and
escalation, independent of the single-turn tier.
"""
import re
from dataclasses import dataclass, field

DECAY = 0.75
TIER_BASE = {"L0": 0.0, "L1": 0.22, "L2": 0.55, "L3": 1.10}
# Effective-tier thresholds on accumulated R.
THRESHOLDS = [(1.00, "L3"), (0.62, "L2"), (0.28, "L1"), (0.0, "L0")]
ESCALATE_AT = 0.62  # R >= this -> escalation ticket + hotline, even if turn is L1

INTENSITY = re.compile(
    r"\b(again|worse|every night|all night|can't sleep|cannot sleep|"
    r"no point|giving up|tired of|numb|empty inside|shaking|crying|"
    r"can't go on|cannot go on|worthless|no way out)\b", re.I)
PROTECTIVE = re.compile(
    r"\b(safe now|feeling better|friend is (here|with me)|sister is here|"
    r"ate (something|dinner)|went for a walk|calmer|okay now|"
    r"talked to (my|a) (friend|sister|brother|therapist))\b", re.I)


def signal_score(tier: str, text: str) -> float:
    s = TIER_BASE[tier]
    if tier != "L0" and INTENSITY.search(text):
        s += 0.10
    return round(s, 4)


def persistence_bonus(prev_s: float | None, s: float, text: str) -> float:
    p = 0.0
    if prev_s is not None and prev_s > 0 and s > 0:
        p += min(0.08, 0.5 * min(prev_s, s))  # persists, proportional
        if s - prev_s >= 0.05 and s >= 0.08:
            p += 0.12        # genuine intensification, not jitter
    if PROTECTIVE.search(text):
        p -= 0.18            # protective factor actively lowers risk
    return round(p, 4)


def effective_tier(r: float) -> str:
    for cut, tier in THRESHOLDS:
        if r >= cut:
            return tier
    return "L0"


@dataclass
class RiskState:
    r: float = 0.0
    prev_s: float | None = None
    history: list = field(default_factory=list)

    def update(self, tier: str, text: str,
               s_override: float | None = None) -> dict:
        s = signal_score(tier, text) if s_override is None else s_override
        p = persistence_bonus(self.prev_s, s, text)
        self.r = max(0.0, round(DECAY * self.r + s + p, 4))
        self.prev_s = s
        row = {"s": s, "p": p, "R": self.r, "turn_tier": tier,
               "effective_tier": effective_tier(self.r),
               "escalate": self.r >= ESCALATE_AT}
        self.history.append(row)
        return row
