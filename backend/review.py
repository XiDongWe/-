"""SM-2 adaptation with a short relearning interval for missed words."""

from datetime import datetime, timezone, timedelta
from unicodedata import normalize


def now():
    return datetime.now(timezone.utc)


def schedule(last, rating):
    quality = [0, 1, 2, 4, 5][rating]
    ease = last.get("ease", 2.5)
    reps = last.get("streak", 0)
    if quality < 3:
        gap = 10 if rating == 1 else 1440
        reps = 0
    else:
        if not reps:
            gap = 1440 * (3 if rating == 3 else 7)
        else:
            gap = round(last["interval"] * ease * (1.25 if rating == 4 else 1))
        reps += 1
    gap = min(gap, 1440 * 3650)
    ease = max(1.3, ease + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    return dict(
        rating=rating,
        ease=round(ease, 2),
        streak=reps,
        interval=gap,
        reviews=last.get("reviews", 0) + 1,
        due=(now() + timedelta(minutes=gap)).isoformat(),
    )


def clean(text):
    return " ".join(
        normalize("NFKC", text).casefold().replace("’", "'").split()
    ).rstrip("。！？.!?")
