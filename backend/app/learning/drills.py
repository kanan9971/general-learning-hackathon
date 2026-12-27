"""Desk maths drill: questions, answers and worked solutions, all from code (no LLM, rule 1). Pure functions.

A drill is fully determined by (seed, mode, topics, level), so the server keeps no answer key: it rebuilds the
questions when the learner submits. Bump VERSION whenever a generator changes, or old drills would be marked wrong."""
import math
import random
from collections.abc import Callable
from dataclasses import dataclass

VERSION = 1
SPRINT_SECONDS, SPRINT_QUESTIONS = 120, 60  # more than anyone finishes, so a sprint never runs dry
TEST_SECONDS, TEST_QUESTIONS = 480, 80


@dataclass(frozen=True)
class DrillQuestion:
    topic: str
    prompt: str
    unit: str  # what to type, e.g. "bp" or "$"
    answer: float
    solution: str
    tolerance: float = 1e-6  # absolute


def _n(x: float) -> str:
    """Plain number: thousands separators, no trailing zeros."""
    s = f"{x:,.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s.replace("-", "−")


def _usd(x: float) -> str:
    return ("−" if x < 0 else "") + f"${_n(abs(x))}"


def _signed(x: float) -> str:
    return ("+" if x > 0 else "") + _n(x)


def _q(topic: str, prompt: str, unit: str, answer: float, solution: str, approx: bool = False) -> DrillQuestion:
    answer = round(answer, 6)
    return DrillQuestion(topic, prompt, unit, answer, solution, max(abs(answer) * 0.02, 1e-6) if approx else 1e-6)


# ---------- generators: (rng, level 0-2) -> question ----------

def arithmetic(r: random.Random, lv: int) -> DrillQuestion:
    kind = r.choice(("add", "sub", "mul", "div", "dec", "pct", "frac"))
    if kind in ("add", "sub"):
        a, b = r.randint(12, (99, 499, 999)[lv]), r.randint(12, (99, 499, 999)[lv])
        return (_q("arithmetic", f"{a} + {b}", "", a + b, f"{a} + {b} = {a + b}") if kind == "add"
                else _q("arithmetic", f"{a} − {b}", "", a - b, f"{a} − {b} = {a - b}"))
    if kind == "mul":
        a, b = r.randint(3, (12, 19, 29)[lv]), r.randint(11, (25, 49, 99)[lv])
        return _q("arithmetic", f"{a} × {b}", "", a * b, f"{a} × {b} = {a * b}")
    if kind == "div":
        b, ans = r.randint(3, (12, 19, 29)[lv]), r.randint(4, (15, 40, 60)[lv])
        return _q("arithmetic", f"{b * ans} ÷ {b}", "", ans, f"{b} × {ans} = {b * ans}")
    if kind == "dec":
        a, b = r.randint(2, 99) / 10, r.randint(2, (9, 30, 99)[lv])
        return _q("arithmetic", f"{_n(a)} × {b}", "", a * b, f"{_n(a)} × {b} = {_n(round(a * b, 2))}")
    if kind == "pct":
        p, b = r.choice((5, 10, 15, 20, 25, 30, 40, 60, 75)), 20 * r.randint(2, (20, 45, 90)[lv])
        return _q("arithmetic", f"{p}% of {b}", "", p * b / 100, f"{b} × {_n(p / 100)} = {_n(p * b / 100)}")
    num, den = r.choice(((1, 4), (3, 4), (2, 5), (3, 5), (1, 8), (3, 8), (5, 8), (7, 8)))
    b = den * r.randint(3, (12, 25, 60)[lv])
    return _q("arithmetic", f"{num}/{den} of {b}", "", num * b / den, f"{b} ÷ {den} × {num} = {num * b // den}")


def percent_bp(r: random.Random, lv: int) -> DrillQuestion:
    kind = r.choice(("bp_of", "bp_change", "pct_move"))
    if kind == "bp_of":
        bp, m = r.choice((5, 10, 15, 20, 25, 40, 50, 75)), r.choice((5, 10, 20, 25, 50, 100))
        k = bp * m / 10
        return _q("percent_bp", f"What is {bp}bp of ${m}m?", "$ thousand", k,
                  f"1bp of $1m is $100, so {bp} × {m} × $100 = ${_n(k)}k")
    if kind == "bp_change":
        a = r.randint(300, 525) / 100
        d = r.choice([x for x in range(-45, 46) if abs(x) >= 3])
        b = round(a + d / 100, 2)
        return _q("percent_bp", f"A yield goes from {a:.2f}% to {b:.2f}%. Change?", "bp (− if lower)", d,
                  f"{b:.2f} − {a:.2f} = {_signed(d / 100)} percentage points = {_signed(d)}bp")
    base, p = 20 * r.randint(2, (10, 20, 40)[lv]), r.choice((-20, -15, -10, -5, 5, 10, 15, 20, 25))
    new = base * (100 + p) / 100
    return _q("percent_bp", f"A stock goes from {base} to {_n(new)}. Percentage move?", "% (− if down)", p,
              f"({_n(new)} − {base}) ÷ {base} = {_signed(p)}%")


def duration(r: random.Random, lv: int) -> DrillQuestion:
    dur = r.choice((2, 4, 5, 8, 10) if lv == 0 else (1.9, 4.5, 6.5, 8.2, 17))
    bp = r.choice((10, 20, 25, 50) if lv < 2 else (12, 15, 35, 75))
    up = r.random() < 0.5
    move = -dur * bp / 100 * (1 if up else -1)
    if lv < 2 or r.random() < 0.5:
        return _q("duration", f"Bond with modified duration {_n(dur)}. Yields {'rise' if up else 'fall'} {bp}bp. Rough price change?",
                  "% (− if down)", move, f"−duration × yield change = −{_n(dur)} × {'+' if up else '−'}{_n(bp / 100)}% = {_n(round(move, 4))}%", True)
    cvx = r.choice((50, 80, 100, 300))
    big = r.choice((100, 200))
    y = big / 10_000 * (1 if up else -1)
    tot = (-dur * y + 0.5 * cvx * y * y) * 100
    return _q("duration", f"Duration {_n(dur)}, convexity {cvx}. Yields {'rise' if up else 'fall'} {big}bp. Price change including convexity?",
              "% (− if down)", tot,
              f"−{_n(dur)} × ({_n(y)}) + ½ × {cvx} × ({_n(y)})² = {_n(round(tot, 3))}%. Convexity adds {_n(round(50 * cvx * y * y, 3))}%", True)


def dv01(r: random.Random, lv: int) -> DrillQuestion:
    kind = r.choice(("calc", "pnl", "hedge"))
    if kind == "calc":
        m, dur = r.choice((1, 5, 10, 20, 50)), r.choice((2, 4, 5, 8) if lv == 0 else (1.9, 4.5, 8.5, 16))
        a = m * 1_000_000 * dur / 10_000
        return _q("dv01", f"${m}m of a bond priced at par, modified duration {_n(dur)}. DV01?", "$ per bp", a,
                  f"${m}m × {_n(dur)} × 0.0001 = ${_n(a)}", True)
    if kind == "pnl":
        d, bp, up = r.choice((2_000, 4_500, 5_000, 8_000, 12_000)), r.randint(2, 12), r.random() < 0.5
        a = -d * bp if up else d * bp
        return _q("dv01", f"You are long bonds with a DV01 of ${d:,}. Yields {'rise' if up else 'fall'} {bp}bp. P&L?", "$ (− if a loss)", a,
                  f"Long bonds {'lose' if up else 'gain'} when yields {'rise' if up else 'fall'}: {d:,} × {bp} = {_usd(abs(a))}, so the P&L is {_usd(a)}", True)
    fut, n = r.choice((20, 40, 65, 80)), r.choice((25, 50, 100, 125, 200))
    return _q("dv01", f"Your position has a DV01 of ${fut * n:,}. One futures contract has a DV01 of ${fut}. Contracts to hedge?", "contracts", n,
              f"{fut * n:,} ÷ {fut} = {n}")


def carry(r: random.Random, lv: int) -> DrillQuestion:
    if r.random() < 0.6:
        m, days = r.choice((10, 20, 25, 50, 100)), r.choice((30, 90, 180) if lv else (90, 180))
        repo = r.randint(30, 48) / 10
        gap = r.choice((-60, -40, -20, 20, 40, 60, 80))
        a = m * 1_000_000 * gap / 10_000 * days / 360
        return _q("carry", f"${m}m bond priced at par, yielding {_n(repo + gap / 100)}%, funded in repo at {_n(repo)}% for {days} days (360-day year). Net carry?",
                  "$ (− if negative)", a, f"${m}m × {_signed(gap)}bp × {days}/360 = {_usd(round(a))}", True)
    dur, slope = r.choice((2, 4, 5, 7, 8)), r.choice((5, 10, 15, 20))
    return _q("carry", f"The curve slopes up {slope}bp per year of maturity and doesn't move. In a year your bond's duration will be {dur}. Roll-down gain?",
              "%", dur * slope / 100, f"The yield rolls down {slope}bp, so the gain is {dur} × {_n(slope / 100)}% = {_n(dur * slope / 100)}%", True)


def fx(r: random.Random, lv: int) -> DrillQuestion:
    kind = r.choice(("cross", "pip", "points"))
    if kind == "cross":
        eur, jpy = r.choice((1.05, 1.1, 1.15, 1.2) if lv < 2 else (1.08, 1.12, 1.17)), r.choice((140, 150, 160))
        return _q("fx", f"EUR/USD is {eur:.2f} and USD/JPY is {jpy}. EUR/JPY?", "", eur * jpy,
                  f"{eur:.2f} × {jpy} = {_n(round(eur * jpy, 2))}", True)
    if kind == "pip":
        m, pips, up = r.choice((1, 2, 5, 10, 20)), r.choice((10, 15, 20, 30, 45)), r.random() < 0.5
        a = m * pips * 100 * (1 if up else -1)
        return _q("fx", f"Long €{m}m EUR/USD. It {'rises' if up else 'falls'} {pips} pips. P&L?", "$ (− if a loss)", a,
                  f"One pip on €1m is $100, so {m} × {pips} × $100 = ${_n(abs(a))} {'gain' if up else 'loss'}")
    spot, us, eu = r.choice((1.0, 1.1, 1.2)), r.choice((4, 4.5, 5)), r.choice((2, 2.5, 3))
    months = r.choice((3, 6, 12) if lv else (12,))
    a = spot * (us - eu) / 100 * months / 12 * 10_000
    return _q("fx", f"EUR/USD spot {spot:.2f}. {months}-month rates: USD {_n(us)}%, EUR {_n(eu)}%. Rough forward points?", "pips (− if a discount)", a,
              f"spot × rate gap × time = {spot:.2f} × {_n((us - eu) / 100)} × {months}/12 = {_n(round(a, 1))} pips. The euro trades at a premium because its rate is lower",
              True)


def options(r: random.Random, lv: int) -> DrillQuestion:
    kind = r.choice(("payoff", "breakeven", "delta") if lv == 0 else ("payoff", "breakeven", "delta", "parity"))
    k = 5 * r.randint(10, 40)
    prem = r.choice((2, 3, 4, 5, 6))
    call = r.random() < 0.5
    word = "call" if call else "put"
    if kind == "payoff":
        s = k + r.choice((-20, -15, -10, -4, 4, 10, 15, 20))
        intrinsic = max(s - k, 0) if call else max(k - s, 0)
        return _q("options", f"You bought a {k}-strike {word} for {prem}. The stock expires at {s}. Profit per share?", "$ (− if a loss)", intrinsic - prem,
                  f"Payoff {intrinsic} − premium {prem} = {_n(intrinsic - prem)}")
    if kind == "breakeven":
        a = k + prem if call else k - prem
        return _q("options", f"You buy a {k}-strike {word} for {prem}. Breakeven at expiry?", "$", a,
                  f"Strike {'+' if call else '−'} premium = {a}")
    if kind == "parity":
        s, p = k + r.choice((-6, -4, -2, 2, 4, 6)), r.randint(7, 12)
        return _q("options", f"Zero rates, no dividends. Stock {s}, {k}-strike put worth {p}. What is the {k}-strike call worth?", "$", p + s - k,
                  f"Put-call parity: C = P + S − K = {p} + {s} − {k} = {p + s - k}")
    n, d = r.choice((10, 20, 50, 100)), r.choice((0.2, 0.25, 0.4, 0.5, 0.6))
    a = n * 100 * d * (1 if call else -1)
    return _q("options", f"You sold {n} {word}s (100 shares each) with a delta of {'' if call else '−'}{_n(d)}. Shares to buy to be delta-neutral?",
              "shares (− if you sell)", a,
              f"Short {word}s leave you {'short' if call else 'long'} delta: {n} × 100 × {_n(d)} = {_n(abs(a))}, so {'buy' if call else 'sell'} that many")


def probability(r: random.Random, lv: int) -> DrillQuestion:
    kind = r.choice(("ev", "die", "coins", "atleast") if lv else ("ev", "die", "coins"))
    if kind == "ev":
        p, win, lose = r.choice((10, 20, 25, 30, 40, 60, 75)), 10 * r.randint(2, 20), 10 * r.randint(1, 10)
        a = p / 100 * win - (1 - p / 100) * lose
        return _q("probability", f"A trade makes ${win} with probability {p}% and otherwise loses ${lose}. Expected value?", "$ (− if a loss)", a,
                  f"{_n(p / 100)} × {win} − {_n(1 - p / 100)} × {lose} = {_n(round(a, 2))}")
    if kind == "die":
        t = r.randint(1, 5)
        ev = sum(x for x in range(1, 7) if x > t)
        return _q("probability", f"Roll a fair die. You are paid the number shown if it is above {t}, otherwise nothing. Fair price?", "$ (2 decimals)", ev / 6,
                  f"({' + '.join(str(x) for x in range(t + 1, 7))}) ÷ 6 = {ev / 6:.2f}", True)
    n = r.choice((3, 4) if lv < 2 else (4, 5, 6))
    if kind == "coins":
        k = r.randint(1, n - 1)
        a = math.comb(n, k) / 2**n * 100
        return _q("probability", f"{n} fair coin flips. Probability of exactly {k} head{'s' if k > 1 else ''}?", "%", a,
                  f"{math.comb(n, k)} ways out of {2**n} = {_n(round(a, 3))}%", True)
    rolls = r.choice((2, 3))
    a = (1 - (5 / 6) ** rolls) * 100
    return _q("probability", f"Roll a fair die {rolls} times. Probability of at least one six?", "%", a,
              f"1 − (5/6)^{rolls} = {a:.1f}%", True)


GENERATORS: dict[str, Callable[[random.Random, int], DrillQuestion]] = {
    "arithmetic": arithmetic, "percent_bp": percent_bp, "duration": duration, "dv01": dv01, "carry": carry,
    "fx": fx, "options": options, "probability": probability,
}
TOPIC_TITLES = {
    "arithmetic": "Mental arithmetic", "percent_bp": "Percent and basis points", "duration": "Duration and convexity",
    "dv01": "DV01 and hedging", "carry": "Carry and roll-down", "fx": "FX crosses, pips and forwards",
    "options": "Option payoffs and delta", "probability": "Expected value and probability",
}
DESK_TOPICS = [t for t in GENERATORS if t != "arithmetic"]
LEVELS = {"beginner": 0, "intermediate": 1, "advanced": 2}


def build(seed: int, mode: str, topics: list[str], level: str) -> list[DrillQuestion]:
    """The 80-in-8 test is always pure arithmetic; a sprint rotates evenly through its topics. No repeats."""
    r = random.Random(seed)
    chosen = ["arithmetic"] if mode == "test" else [t for t in GENERATORS if t in topics] or DESK_TOPICS
    out: list[DrillQuestion] = []
    seen: set[str] = set()
    want = TEST_QUESTIONS if mode == "test" else SPRINT_QUESTIONS
    while len(out) < want:
        block = chosen[:]
        r.shuffle(block)
        for topic in block:
            for _ in range(30):
                q = GENERATORS[topic](r, LEVELS[level])
                if q.prompt not in seen:
                    break
            seen.add(q.prompt)
            out.append(q)
    return out[:want]


def is_correct(q: DrillQuestion, given: float | None) -> bool:
    return given is not None and math.isfinite(given) and abs(given - q.answer) <= q.tolerance + 1e-9
