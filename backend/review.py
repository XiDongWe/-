"""FSRS-6 memory model with Haru's ten-minute relearning step.
https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm
Keep in sync with frontend/src/memory.ts.
"""

from datetime import datetime, timezone, timedelta
from math import exp, floor
from unicodedata import normalize

W = (
    0.212,
    1.2931,
    2.3065,
    8.2956,
    6.4133,
    0.8334,
    3.0194,
    0.001,
    1.8722,
    0.1666,
    0.796,
    1.4835,
    0.0614,
    0.2629,
    1.6483,
    0.6014,
    1.8729,
    0.5425,
    0.0912,
    0.0658,
    0.1542,
)


def now():
    return datetime.now(timezone.utc)


def initial(g):
    return W[4] - exp(W[5] * (g - 1)) + 1


def schedule(last, rating):
    at = now()
    g = rating
    w = W
    count = last.get("reviews", 0)
    lapses = last.get("lapses", 0)
    if not count:
        stability, difficulty = w[g - 1], initial(g)
    else:
        # Legacy records have due and interval but no explicit review time.
        gap = last["interval"]
        previous = (
            datetime.fromisoformat(last["last"])
            if last.get("last")
            else datetime.fromisoformat(last["due"]) - timedelta(minutes=gap)
        )
        days = max(0, (at - previous).total_seconds() / 86400)
        s = last.get("stability", max(0.212, gap / 1440))
        d = last.get("difficulty", max(1, initial(last.get("rating", 3))))
        damped = d - w[6] * (g - 3) * (10 - d) / 9
        difficulty = w[7] * initial(4) + (1 - w[7]) * damped
        if days < 1:
            difficulty = max(d, difficulty)
            # Repeated taps must not manufacture long-term recall.
            gain = exp(w[17] * (g - 3 + w[18])) * s ** (-w[19])
            stability = s * min(1, gain) if g < 3 else s
        else:
            recall = (1 + (0.9 ** (-1 / w[20]) - 1) * days / s) ** (-w[20])
            if g == 1:
                lapses += 1
                stability = min(
                    s,
                    w[11]
                    * d ** (-w[12])
                    * ((s + 1) ** w[13] - 1)
                    * exp(w[14] * (1 - recall)),
                )
            else:
                bonus = w[15] if g == 2 else w[16] if g == 4 else 1
                stability = s * (
                    1
                    + exp(w[8])
                    * (11 - d)
                    * s ** (-w[9])
                    * (exp(w[10] * (1 - recall)) - 1)
                    * bonus
                )
    stability = round(max(0.1, min(3650, stability)), 6)
    interval = 10 if g == 1 else 1440 * max(1, floor(stability + 0.5))
    if count and g > 1 and (last.get("rating") == 1 or (days < 1 and gap == 1440)):
        interval = 1440
    # Keep the first attempt of the Shanghai study day for weekly diagnostics.
    day = (at + timedelta(hours=8)).date().isoformat()
    first = last.get("first", g) if last.get("studyDay") == day else g
    return dict(
        studyDay=day,
        first=first,
        rating=g,
        reviews=count + 1,
        interval=interval,
        stability=stability,
        difficulty=round(max(1, min(10, difficulty)), 6),
        lapses=lapses,
        last=at.isoformat(),
        due=(at + timedelta(minutes=interval)).isoformat(),
    )


def clean(text):
    return " ".join(
        normalize("NFKC", text).casefold().replace("’", "'").split()
    ).rstrip("。！？.!?")
