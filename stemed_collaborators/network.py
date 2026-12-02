"""The topic map: interests grouped into topics, and how topics connect.

Interests written slightly differently ("New media", "new media studies") are grouped when their words match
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


SAME = {"math": "mathematics", "maths": "mathematics", "stats": "statistics", "ed": "education", "edu": "education",
        "dei": "equity", "deij": "equity", "pd": "professional development", "ai": "artificial intelligence",
        "ml": "machine learning", "k12": "k 12", "undergrad": "undergraduate", "grad": "graduate"}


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
    t = " ".join(SAME.get(w, w) for w in t.split())   # "Math education" and "Mathematics education" are one topic
    return frozenset(stem(w) for w in t.split() if w not in STOP and len(w) > 1 or w in {"k", "12"})


def similarity(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def build_network(cards: list) -> dict:
    """cards: [{"id": "p0", "interests": [...], "offers": [...], "needs": [...]}, ...]."""
    groups = {}                        # word set -> topic
    for c in cards:
        for kind, items in (("has", c.get("interests") or []), ("offer", c.get("offers") or []), ("need", c.get("needs") or [])):
            for text in items:
                key = words(text)
                if not key:
                    continue
                g = groups.setdefault(key, {"names": Counter(), "has": set(), "offer": set(), "need": set()})
                g["names"][text.strip()] += 1
                g[kind].add(c["id"])

    def size(g):
        return len(g["has"] | g["offer"] | g["need"])

    keep = [k for k, g in groups.items() if size(g) >= 2 or g["offer"] or g["need"]]
    keep.sort(key=lambda k: (-size(groups[k]), sorted(groups[k]["names"])[0].lower()))
    keep = keep[:MAX_TOPICS]
    index = {k: i for i, k in enumerate(keep)}

    topics = []
    for k in keep:
        g = groups[k]
        # The label is the most common spelling; on a tie, a capitalized one, then the shortest.
        label = sorted(g["names"].items(), key=lambda kv: (-kv[1], not kv[0][:1].isupper(), len(kv[0]), kv[0]))[0][0]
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
    offers = [(c["id"], o, words(o)) for c in cards for o in c.get("offers") or []]
    matches = []
    for c in cards:
        for need in c.get("needs") or []:
            nw = words(need)
            for oid, offer, ow in offers:
                if oid != c["id"] and nw and similarity(nw, ow) >= SIMILAR:
                    matches.append([c["id"], need, oid, offer])
    return {"topics": topics, "links": links, "matches": matches}


def _order(card_id: str):
    return (card_id[0] != "o", int(card_id[1:]))
