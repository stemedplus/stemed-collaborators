"""How much of a STEMEd+ person someone is, for putting them near the top of STEMEd+ People to Meet.

Four signals, each worth one point:

    library      they have work in the STEMEd+ Library (same family name and first name as an author)
    group        they belong to a STEMEd+ group (the group ids on stemedplus.github.io/stemed-lists/groups.json)
    interests    an academic interest is in a STEM+ field or about STEM+ education: any field on the shared
                 STEMEd+ disciplines list (config/stemedplus_disciplines.json, copied from stemed-groups, like the
                 other boards' copies), AI and data terms such as machine learning, or teaching, curriculum, DBER...
    offer_need   they added an "Offer:" or "Need:" interest, the STEMEd+ way of saying what they bring and seek

The Library list and the group list are read from two other STEMEd+ boards, which refresh them daily:

    https://stemedplus.github.io/stemed-start-here/profile-helper/library.json   (scripts/library_index.py there)
    https://stemedplus.github.io/stemed-lists/groups.json

When either can't be read, people keep the signal they had in the last good copy, so an outage doesn't
reshuffle the page.
"""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Callable, List, Optional, Set, Tuple

from . import commons

LIBRARY = "https://stemedplus.github.io/stemed-start-here/profile-helper/library.json"
GROUPS = "https://stemedplus.github.io/stemed-lists/groups.json"
OLD_GROUPS = "https://stemedplus.github.io/stemed-groups/groups.json"   # the Lists board's address before it moved
SIGNALS = ("library", "group", "interests", "offer_need")

DISCIPLINES = Path(__file__).resolve().parent.parent / "config" / "stemedplus_disciplines.json"

# STEM+ fields the disciplines list leaves out on purpose (it is about education research): AI and data.
MORE_STEM = re.compile(r"\b(?:machine learning|deep learning|reinforcement learning|artificial intelligence|neural networks?|"
                       r"natural language processing|computer vision|data sciences?|data analytics|big data|robotics|"
                       r"bioinformatics|computational \w+|algorithms?|software (?:engineering|development)|coding|"
                       r"programming|large language models?|llms?|human[- ]computer interaction|data (?:visuali[sz]ation|"
                       r"analysis)|statistic\w*|biostatistic\w*|calculus|algebra\w*|geometry|topology|combinatorics|"
                       r"complex systems|biodiversity|neuroscien\w*|oceanograph\w*|geographic information systems?)\b", re.I)
MORE_STEM_ACRONYMS = re.compile(r"\b(?:AI|ML|NLP|LLMs?|HCI|GIS|STEM|STEAM|DBER)\b")


@lru_cache(maxsize=None)
def discipline_rules() -> list:
    """(words, acronyms) patterns for each field on the shared STEMEd+ disciplines list."""
    rules = []
    for d in json.loads(DISCIPLINES.read_text(encoding="utf-8"))["disciplines"]:
        m = d.get("match") or {}
        words = re.compile(r"\b(?:" + m["terms"] + r")\b", re.I) if m.get("terms") else None
        acronyms = re.compile(r"\b(?:" + "|".join(map(re.escape, m["acronyms"])) + r")\b") if m.get("acronyms") else None
        rules.append((words, acronyms))
    return rules


def stem_interest(text: str) -> bool:
    """A STEM+ field (disciplines list, AI and data) or STEM+ education."""
    if EDUCATION.search(text) or MORE_STEM.search(text) or MORE_STEM_ACRONYMS.search(text):
        return True
    return any((w and w.search(text)) or (a and a.search(text)) for w, a in discipline_rules())


# Interests about STEM+ education. Plain "learning" is too broad on its own, so it needs a neighbor.
EDUCATION = re.compile(
    r"\b(?:stem|steam|dber|education(?:al)?|teach(?:ing|ers?)|pedagog\w*|curricul\w*|instruction(?:al)?|classrooms?|"
    r"outreach|mentoring|literacy|learners?|(?:student|science|active|informal|inquiry|project|problem|place|game|"
    r"experiential|online|community|collaborative)[- ]?(?:based )?learning|learning (?:sciences?|research|"
    r"outcomes?|progressions?|assistants?)|concept inventor\w*|misconceptions?|science communication|"
    r"public engagement|broadening participation|k-?12|undergraduate|graduate students?|faculty development|"
    r"professional development|assessments?)\b", re.I)


TITLES = {"dr", "prof", "professor", "mr", "mrs", "ms", "mx", "phd", "md", "edd", "jr", "sr", "ii", "iii"}


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def read_json(url: str, get: Callable = commons.http_get) -> Optional[dict]:
    status, body = get(url)
    if status != 200:
        return None
    try:
        data = json.loads(body)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def fetch_sources(get: Callable = commons.http_get) -> Tuple[Optional[list], Optional[Set[int]]]:
    """(Library authors as [(family, given), ...] per work, STEMEd+ group ids). None for one that can't be read."""
    lib = read_json(LIBRARY, get)
    works = lib.get("works") if lib else None
    authors = [w.get("a") or [] for w in works] if isinstance(works, list) and works else None
    grp = read_json(GROUPS, get) or read_json(OLD_GROUPS, get)
    groups = grp.get("groups") if grp else None
    ids = {g["id"] for g in groups if isinstance(g, dict) and isinstance(g.get("id"), int)} if groups else None
    return authors, ids


def name_key(record: dict) -> Optional[Tuple[str, str]]:
    """(family name, first given name) from the members list, folded for comparison."""
    family = fold(record.get("last_name") or "")
    given = fold(record.get("first_name") or "")
    if not family or not given:
        parts = [w for w in fold(record.get("name") or "").split() if w not in TITLES]
        if len(parts) < 2:
            return None
        given, family = parts[0], parts[-1]
    return family.split()[-1], given.split()[0]


def same_given(a: str, b: str) -> bool:
    """First names agree: equal, one a short form of the other (Chris, Christopher), or initials agree when
    either side has only an initial. A full name never matches a different full name with the same initial."""
    if not a or not b:
        return False
    if len(a) == 1 or len(b) == 1:
        return a[0] == b[0]
    return a.startswith(b) or b.startswith(a)


def in_library(record: dict, library_authors: List[list]) -> bool:
    key = name_key(record)
    if not key:
        return False
    for authors in library_authors:
        for pair in authors:
            if len(pair) == 2 and pair[0] and pair[1]:
                fam, giv = fold(pair[0]).split(), fold(pair[1]).split()
                if fam and giv and fam[-1] == key[0] and same_given(key[1], giv[0]):
                    return True
    return False


def in_group(profile_groups, stemed_ids: Set[int]) -> bool:
    return any(isinstance(g, dict) and g.get("id") in stemed_ids for g in profile_groups or [])


def signals(card: dict, record: dict, profile_groups, library_authors: Optional[list],
            stemed_ids: Optional[Set[int]], old: Optional[List[str]] = None) -> List[str]:
    """Which of SIGNALS this person has. A source that is None (unread) keeps the old value for that signal."""
    old = old or []
    have = set()
    if library_authors is None:
        have |= {"library"} & set(old)
    elif in_library(record, library_authors):
        have.add("library")
    if stemed_ids is None or profile_groups is None:
        have |= {"group"} & set(old)
    elif in_group(profile_groups, stemed_ids):
        have.add("group")
    if any(stem_interest(i) for i in card.get("interests", []) + card.get("offers", []) + card.get("needs", [])):
        have.add("interests")
    if card.get("offers") or card.get("needs"):
        have.add("offer_need")
    return [s for s in SIGNALS if s in have]
