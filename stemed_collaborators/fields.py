"""The shared STEMEd+ disciplines and the four STEMEd+ topics, for the Browse rows above the cards.

Each card (person or organization) gets the disciplines and topics its interests, offers and needs match, using the
same matching words as every STEMEd+ board:

    config/stemedplus_disciplines.json   the 17 disciplines (master copy: stemedplus/stemedplus-theme)
    config/stemedplus_topics.json        the 4 topics (master copy: stemedplus/stemed-atlas)

So like terms count as one: "geology", "earth science" and "geoscience" are all Earth Science.
"""
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import List, Tuple

CONFIG = Path(__file__).resolve().parent.parent / "config"


def _rules(name: str, key: str) -> List[Tuple[str, str, object, object]]:
    out = []
    for d in json.loads((CONFIG / name).read_text(encoding="utf-8"))[key]:
        m = d.get("match") or {}
        words = re.compile(r"\b(?:" + m["terms"] + r")\b", re.I) if m.get("terms") else None
        acronyms = re.compile(r"\b(?:" + "|".join(map(re.escape, m["acronyms"])) + r")\b") if m.get("acronyms") else None
        out.append((d["id"], d["label"], words, acronyms))
    return out


@lru_cache(maxsize=None)
def disciplines():
    return _rules("stemedplus_disciplines.json", "disciplines")


@lru_cache(maxsize=None)
def topics():
    return _rules("stemedplus_topics.json", "topics")


def _hits(rules, texts: List[str]) -> List[str]:
    return [i for i, _, w, a in rules if any((w and w.search(t)) or (a and a.search(t)) for t in texts)]


def texts(card: dict) -> List[str]:
    return [str(x) for x in (card.get("interests") or []) + (card.get("offers") or []) + (card.get("needs") or [])]


def tag(card: dict) -> Tuple[List[str], List[str]]:
    """(discipline ids, topic ids) the card's interests, offers and needs match."""
    t = texts(card)
    return _hits(disciplines(), t), _hits(topics(), t)


def covered(text: str) -> bool:
    """True when a discipline or topic already counts this interest (so it needn't be a separate Popular tag)."""
    return bool(_hits(disciplines(), [text]) or _hits(topics(), [text]))


def browse(cards: List[dict]) -> dict:
    """Counts for the Browse rows: all four topics, in their own order; disciplines anyone matches, most first."""
    tn = {i: 0 for i, *_ in topics()}
    dn = {i: 0 for i, *_ in disciplines()}
    for c in cards:
        for i in c.get("fd") or []:
            dn[i] += 1
        for i in c.get("ft") or []:
            tn[i] += 1
    return {
        "topics": [{"id": i, "label": label, "n": tn[i]} for i, label, *_ in topics()],
        "disciplines": sorted(({"id": i, "label": label, "n": dn[i]} for i, label, *_ in disciplines() if dn[i]),
                              key=lambda x: (-x["n"], x["label"].lower())),
    }
