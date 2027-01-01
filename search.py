"""Rank short study notes by the number of distinct matching words."""

import json
import re
from pathlib import Path

NOTES = json.loads(Path(__file__).with_name("notes.json").read_text(encoding="utf-8"))
STOP_WORDS = {"a", "an", "and", "are", "do", "does", "how", "in", "is", "of",
              "on", "the", "to", "what", "when", "why", "with"}


def keywords(text):
    words = re.findall(r"[^\W_]+", text.casefold())
    return set(words) - STOP_WORDS


def search(query):
    terms = keywords(query)
    matches = []
    for note in NOTES:
        words = keywords(note["title"] + " " + note["text"])
        score = len(terms & words)
        if score:
            matches.append({
                "title": note["title"],
                "excerpt": note["text"],
                "score": score,
            })

    # Python's stable sort keeps the file order for equal scores.
    matches.sort(key=lambda match: match["score"], reverse=True)
    return matches[:3]
