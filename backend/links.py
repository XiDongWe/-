"""Choose a few previously studied items, independently of new-material quotas."""

from datetime import datetime, timedelta
import re
from .review import clean


def select_links(latest, at):
    def choose(items, cap):
        candidates = []
        for item in items.values():
            r = item["review"]
            due = datetime.fromisoformat(r["due"])
            last = due - timedelta(minutes=r.get("interval", 0))
            weak = min(r["rating"], r.get("first", 4)) < 3
            if due > at and not (weak and last >= at - timedelta(days=7)):
                continue
            if len(item["text"]) <= 64:
                candidates.append((due > at, not weak, due, item["text"]))
        return [v[-1] for v in sorted(candidates)[:cap]]

    return {
        "words": choose(latest["words"], 3),
        "grammar": choose(latest["grammar"], 1),
    }


def linked(course, links, lang):
    lines = course.reading.lines
    # Inflected forms can be identified by their dictionary form in the analysis.
    text = clean(" ".join(l.ko + " " + l.analysis for l in lines))

    def hit(term):
        key = clean(term)
        if not key:
            return False
        if lang == "en":
            return bool(re.search(r"(?<![a-z])" + re.escape(key) + r"(?![a-z])", text))
        return key in text

    return all(
        not group or any(hit(x) for x in group)
        for group in (
            [w.ko for w in course.words],
            [g.name for g in course.grammar],
            links.get("words", []),
            links.get("grammar", []),
        )
    )
