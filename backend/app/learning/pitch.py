"""Pitch practice rules that need no AI: level checks, question angles, fallback pushbacks and scoring. Pure."""
from ..schemas.pitch import CRITERIA, LevelCheck, PitchStructure

TURNS = 3
PITCH_SECONDS, REPLY_SECONDS = 90, 60
TITLES = {"structure": "Structure", "catalyst": "Thesis and catalyst", "priced_in": "What's priced in",
          "risk": "Risk management", "pushback": "Handling pushback"}
ANGLES = ("priced_in", "opposite", "risk", "catalyst", "expression")
FALLBACK_QUESTIONS = {
    "priced_in": "Everyone on this floor has read the same headlines. Why isn't your view already in the price?",
    "opposite": "Suppose your catalyst comes out the other way. What happens to this trade, and what do you do first?",
    "risk": "Why is your stop where it is, and what would you see in the market before it gets hit?",
    "catalyst": "What exactly makes this move happen inside your timeframe, rather than some time later?",
    "expression": "Why is this the best way to express the view? What would an alternative give you or cost you?",
}


def check_levels(s: PitchStructure) -> LevelCheck:
    up = s.direction == "up"
    reward = s.target - s.entry if up else s.entry - s.target
    risk = s.entry - s.stop if up else s.stop - s.entry
    way, other = ("above", "below") if up else ("below", "above")
    if reward <= 0:
        return LevelCheck(ok=False, problem=f"You need the level to go {s.direction}, so the target must be {way} your entry.")
    if risk <= 0:
        return LevelCheck(ok=False, problem=f"You need the level to go {s.direction}, so the stop must be {other} your entry.")
    return LevelCheck(ok=True, reward_to_risk=round(reward / risk, 1))


def next_angles(used: list[str], check: LevelCheck) -> list[str]:
    """Angles still open, most useful first. A trade that risks more than it makes gets asked about risk early."""
    order = list(ANGLES)
    if check.reward_to_risk is not None and check.reward_to_risk < 1:
        order.remove("risk")
        order.insert(0, "risk")
    return [a for a in order if a not in used]


def overall(scores: dict[str, int]) -> int:
    return round(100 * sum(scores[c] for c in CRITERIA) / (4 * len(CRITERIA)))
