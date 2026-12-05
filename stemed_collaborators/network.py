"""The topic map: interests grouped into topics, and how topics connect.

Interests written slightly differently ("Math education", "Mathematics Education") are grouped when their words match
after a light clean-up. Two topics are linked when their words overlap enough, or when at least two people list
both. Offer: and Need: interests are topics too, so a need can be matched with someone's offer.
"""
import re
from collections import Counter, defaultdict
from itertools import combinations

# Words that say little about what a topic is; they are left out when comparing.
STOP = {"a", "an", "and", "of", "the", "in", "for", "to", "on", "with", "at", "by", "from", "or", "&",
        "study", "studies", "research", "theory", "theories", "field", "fields", "area", "areas", "topic", "topics",
        "help", "support", "general", "other"}
SIMILAR = 0.5       # share of words two topics must have in common to be linked
SHARED = 2          # people who must list both topics for them to be linked by people
MAX_LINKS = 6       # strongest links kept for each topic, so the map stays readable
MAX_TOPICS = 400    # most-listed topics kept on the map

# The map is about STEM education. Knowledge Commons members from other fields list topics such as "Literary
# theory" or "Jewish studies"; those stay on their cards but are left off the map. A topic is on the map when one
# of its words is in this list (or in "map_topic_words" in config/site.json), or when someone offers or needs it.
STEMED_WORDS = set("""
education educational educator teaching teacher teach learning learner pedagogy pedagogical curriculum instruction
instructional classroom school student undergraduate graduate k 12 preschool childhood literacy numeracy
assessment evaluation psychometric measurement equity inclusion diversity broadening mentoring mentor training
stem steam science scientific mathematics statistics statistical data computing computer computational programming
software coding engineering technology technological ai artificial intelligence machine robotics
physics chemistry biology biological geology geoscience earth environmental environment climate ecology
sustainability astronomy ocean marine atmospheric energy agriculture agricultural health medical medicine
neuroscience cognitive cognition psychology psychological gis cartography geospatial visualization astrophysics
research method methods qualitative quantitative mixed survey sts open oer access repository metaresearch
scholarly citizen museum informal outreach engagement
""".split())
# Words that mark a topic as outside STEM education even when it has a word above ("Political Science",
# "Science fiction", "Environmental humanities"), unless it is about teaching ("Pedagogy of literature").
NOT_STEMED = set("""
humanities fiction literature literary poetry theology religion religious jewish islamic biblical political
music art aesthetics philosophy history historical business finance financial corporate private marketing bibliography
""".split())
# Topics that stay on the map whatever their words (add more with "map_keep" in config/site.json).
KEEP = ["Environmental humanities"]
TEACHING = set("education teaching teacher pedagogy curriculum learning classroom instruction school student".split())


SAME = {"math": "mathematics", "maths": "mathematics", "stats": "statistics", "ed": "education", "edu": "education",
        "dei": "equity", "deij": "equity", "pd": "professional development", "ai": "artificial intelligence",
        "ml": "machine learning", "k12": "k 12", "undergrad": "undergraduate", "grad": "graduate",
        "agricultural": "agriculture", "environmental": "environment", "educational": "education",
        "biological": "biology", "geological": "geology", "statistical": "statistics", "scientific": "science",
        "oer": "open educational resources", "oep": "open educational practices"}
# Topics sharing one of these words belong together even when the rest of their words differ:
# OER, Open Science, Open access, Open data and Open scholarship are all part of open scholarship.
THEMES = {"open"}
SPELLED_OUT = {"oer": "Open educational resources (OER)", "oep": "Open educational practices (OEP)",
               "gis": "GIS (geographic information systems)", "sts": "Science and technology studies (STS)"}


def stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def words(text: str) -> frozenset:
    """The meaningful words of an interest, lightly stemmed: "Science Teachers" -> {science, teacher}."""
    t = re.sub(r"\(.*?\)", " ", str(text).lower()).replace("&", " and ")
    t = re.sub(r"[^a-z0-9+]+", " ", t)
    for _ in range(2):   # twice, so "OER" -> "open educational resources" -> "open education resources"
        t = " ".join(SAME.get(w, w) for w in t.split())   # "Math education" and "Mathematics education" are one topic
    return frozenset(stem(w) for w in t.split() if w not in STOP and len(w) > 1 or w in {"k", "12"})


def similarity(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def edits1(a: str, b: str) -> bool:
    """True when b is a one-letter slip of a: one letter added, dropped, changed, or two letters swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def spelling_fixes(texts: list) -> dict:
    """Map misspelled words to the spelling most people use: {"artifical": "artificial"}.
    Only words of seven or more letters, so short words that differ by a letter ("biology", "ecology") stay apart."""
    count = Counter(w for t in texts for w in words(t))
    fixes = {}
    for w in sorted(count, key=lambda x: (-count[x], x)):
        if len(w) < 7 or w in fixes:
            continue
        for v in count:
            if v != w and v not in fixes and len(v) >= 7 and count[v] <= count[w] and v not in _STEMED and edits1(w, v):
                fixes[v] = w
    return fixes


def on_map(key: frozenset, extra_words: set, leave_out: set, label: str, keep: set = frozenset()) -> bool:
    if label.lower() in leave_out:
        return False
    if key in keep:
        return True
    if key & extra_words:
        return True
    if key & _NOT and not key & _TEACH:
        return False
    return bool(key & _STEMED)


# The word lists, written the way topics are compared ("physics" -> "physic", "humanities" -> "humanity").
_STEMED = {stem(SAME.get(w, w)) for w in STEMED_WORDS}
_NOT = {stem(w) for w in NOT_STEMED}
_TEACH = {stem(w) for w in TEACHING}


def _grouped(cards: list) -> tuple:
    """(spelling fixes, {word set: {"names", "has", "offer", "need"}}): every interest, offer and need, with the
    spellings of one topic grouped together."""
    fixes = spelling_fixes([t for c in cards for k in ("interests", "offers", "needs") for t in c.get(k) or []])
    groups = {}                        # word set -> topic
    for c in cards:
        for kind, items in (("has", c.get("interests") or []), ("offer", c.get("offers") or []), ("need", c.get("needs") or [])):
            for text in items:
                key = frozenset(fixes.get(w, w) for w in words(text))
                if not key:
                    continue
                g = groups.setdefault(key, {"names": Counter(), "has": set(), "offer": set(), "need": set()})
                g["names"][text.strip()] += 1
                g[kind].add(c["id"])
    return fixes, groups


def size(g: dict) -> int:
    return len(g["has"] | g["offer"] | g["need"])


def label_of(g: dict) -> str:
    # The most common spelling; on a tie, a capitalized one, then the shortest. A bare abbreviation is spelled out.
    label = sorted(g["names"].items(), key=lambda kv: (-kv[1], not kv[0][:1].isupper(), len(kv[0]), kv[0]))[0][0]
    return SPELLED_OUT.get(label.strip().lower(), label)


def all_topics(cards: list) -> list:
    """Every topic people list, spellings grouped, most listed first: [{"label", "also", "n"}]. Unlike the map,
    nothing is left out here; callers choose."""
    _, groups = _grouped(cards)
    out = [{"label": label_of(g), "also": sorted(g["names"]), "n": size(g)} for g in groups.values()]
    out.sort(key=lambda t: (-t["n"], t["label"].lower()))
    return out


def build_network(cards: list, extra_words=(), leave_out=(), keep=()) -> dict:
    """cards: [{"id": "p0", "interests": [...], "offers": [...], "needs": [...]}, ...]."""
    extra_words = {stem(w.lower()) for w in extra_words}
    keep = {words(t) for t in list(KEEP) + list(keep)}
    leave_out = {t.lower() for t in leave_out}
    fixes, groups = _grouped(cards)

    keep = [k for k, g in groups.items()
            if g["offer"] or g["need"] or on_map(k, extra_words, leave_out, label_of(g), keep)]
    keep.sort(key=lambda k: (-size(groups[k]), sorted(groups[k]["names"])[0].lower()))
    keep = keep[:MAX_TOPICS]
    index = {k: i for i, k in enumerate(keep)}

    topics = []
    for k in keep:
        g = groups[k]
        label = label_of(g)
        topics.append({
            "label": label,
            "ids": sorted(g["has"] | g["offer"] | g["need"], key=_order),
            "offer": sorted(g["offer"], key=_order),
            "need": sorted(g["need"], key=_order),
            "also": sorted(n for n in g["names"] if n != label)[:5],
        })

    # Links: overlapping words, and people listing both.
    scores = defaultdict(float)
    kinds = {}
    for a, b in combinations(keep, 2):
        s = similarity(a, b)
        if a & b & THEMES:
            s = max(s, SIMILAR)
        if s >= SIMILAR:
            scores[(index[a], index[b])] = s
            kinds[(index[a], index[b])] = "words"
    holders = defaultdict(set)
    for i, k in enumerate(keep):
        for cid in groups[k]["has"] | groups[k]["offer"] | groups[k]["need"]:
            holders[cid].add(i)
    shared = Counter()
    for ts in holders.values():
        for a, b in combinations(sorted(ts), 2):
            shared[(a, b)] += 1
    for pair, n in shared.items():
        if n >= SHARED:
            scores[pair] = max(scores[pair], min(1.0, 0.25 + 0.15 * n))
            kinds[pair] = "both" if kinds.get(pair) == "words" else "people"
    best = defaultdict(list)
    for (a, b), s in scores.items():
        best[a].append((s, b))
        best[b].append((s, a))
    kept = set()
    for a, lst in best.items():
        for s, b in sorted(lst, reverse=True)[:MAX_LINKS]:
            kept.add((min(a, b), max(a, b)))
    links = [[a, b, round(scores[(a, b)], 2), kinds[(a, b)]] for a, b in sorted(kept)]

    # Possible matches: someone's need and someone else's offer with the same or similar words.
    def fixed(text):
        return frozenset(fixes.get(w, w) for w in words(text))
    offers = [(c["id"], o, fixed(o)) for c in cards for o in c.get("offers") or []]
    matches = []
    for c in cards:
        for need in c.get("needs") or []:
            nw = fixed(need)
            for oid, offer, ow in offers:
                if oid != c["id"] and nw and similarity(nw, ow) >= SIMILAR:
                    matches.append([c["id"], need, oid, offer])
    return {"topics": topics, "links": links, "matches": matches}


def _order(card_id: str):
    return (card_id[0] != "o", int(card_id[1:]))
