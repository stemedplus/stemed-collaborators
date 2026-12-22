"""Turn STEMEd+ Commons profiles into the cards on the STEMEd+ People to Meet page.

    python -m stemed_collaborators --refresh      read Commons and update data/collaborators.json (not in Git)

Who gets a card (config/site.json, "listing"):
  * The member is in the STEMEd+ members list of the Profiles API (which decides membership). Everyone gets a card,
    with or without academic interests; a card without interests invites the member to add some.
  * When "opt_in_required" is true, their academic interests must also include the opt-in interest
    (for example "open to collaboration"). While it is false (the default), everyone with interests counts as
    opted in, and the page says so.
  * Usernames in "exclude" never get a card (for anyone who asks to be left out).

Only public profile fields are kept: name, username, institution, ORCID iD, photo, interests, and an email address
if the member put one in their public About text (Knowledge Commons profiles have no email field). The email is
kept in two parts, so the page's data holds no plain address for harvesters; the page joins them into a link.

Order (see order()): STEMEd+ people first (stemed.py: work in the STEMEd+ Library, a STEMEd+ group, STEM+
interests, Offer:/Need: interests). Among them, people with an Offer: or Need: come first, then people with
interests, then the rest. Then everyone else: cards with a photo or interests, then empty profiles. Newest
members first within each. The Profiles API has no join date, but
its members list runs oldest to newest, so each card keeps its place in that list ("joined", higher is newer).
Each card also keeps "first_seen", the date a refresh first found the member, for the "New this month" badge. People
already on the page when dates began to be kept, or on a first run with no saved copy, have no date (null), so
nobody is wrongly marked new.

data/collaborators.json holds people's profile details, so it is never committed (it is in .gitignore). The
daily workflow keeps the last good copy in the GitHub Actions cache, not in the repository: it restores the
newest copy before a refresh and saves the result after. A refresh replaces it only when the whole members list
was read, so a Commons outage never empties the page. With no saved copy (an empty cache, or a fresh
checkout), the refresh starts from nothing.
"""
import datetime as dt
import json
import re
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Tuple

from . import commons, stemed

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "collaborators.json"
CONFIG = ROOT / "config" / "site.json"

MIN_KEPT = 0.5          # a refresh may not drop below half of the cards in the last good copy
PHOTO = re.compile(r"^https://[^\s\"'<>]+$")


def load_config(path: Path = CONFIG) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def listing_rules(config: dict) -> Tuple[bool, str, set]:
    rules = config.get("listing") or {}
    return (bool(rules.get("opt_in_required")),
            str(rules.get("opt_in_interest") or "open to collaboration").strip(),
            {str(u).lower() for u in rules.get("exclude") or []})


def same(a: str, b: str) -> bool:
    return re.sub(r"[^a-z0-9]+", " ", a.lower()).strip() == re.sub(r"[^a-z0-9]+", " ", b.lower()).strip()


def why_not(username: str, data: dict, config: dict) -> Optional[str]:
    """Why a profile gets no card ("excluded", "not_opted_in"), or None.

    Membership comes from the STEMEd+ members list itself. The profile's own "memberships" flags are not used:
    they disagree with each other ("STEMED+" and "STEMEd+") and with the list."""
    required, opt_in, exclude = listing_rules(config)
    if username.lower() in exclude:
        return "excluded"
    all_interests = commons.interests(data)
    if required and not any(same(i, opt_in) for i in all_interests):
        return "not_opted_in"
    return None


# Members can add "Offer: ..." and "Need: ..." as academic interests. A few common spellings count; a colon (or a
# spaced dash) must follow the word, so ordinary interests such as "Needs assessment" are left alone.
OFFER = re.compile(r"^\s*(?:i\s+can\s+offer|can\s+offer|i\s+offer|what\s+i\s+offer|offering|offers?)\s*(?::|\s[-–—])\s*(.+)$", re.I)
NEED = re.compile(r"^\s*(?:i\s+need|what\s+i\s+need|needs?|needed|seeking|seek|looking\s+for|wanted)\s*(?::|\s[-–—])\s*(.+)$", re.I)


def split_interests(items: List[str]) -> Tuple[List[str], List[str], List[str]]:
    """(plain interests, offers, needs), with the "Offer:" or "Need:" prefix taken off."""
    plain, offers, needs = [], [], []
    for item in items:
        m = OFFER.match(item)
        n = None if m else NEED.match(item)
        if m and m.group(1).strip():
            offers.append(m.group(1).strip())
        elif n and n.group(1).strip():
            needs.append(n.group(1).strip())
        else:
            plain.append(item)
    return plain, offers, needs


def to_card(username: str, data: dict, config: dict) -> Optional[dict]:
    """The card for one profile, or None when it should not be shown."""
    if why_not(username, data, config):
        return None
    _, opt_in, _ = listing_rules(config)
    all_interests = commons.interests(data)
    opted_in = any(same(i, opt_in) for i in all_interests)
    shown, offers, needs = split_interests([i for i in all_interests if not same(i, opt_in)])
    name = re.sub(r"\s+", " ", str(data.get("name") or "")).strip() or username
    photo = str(data.get("avatar") or "").strip()
    orcid = str(data.get("orcid") or "").strip()
    return {
        "username": username,
        "name": name,
        "institution": re.sub(r"\s+", " ", str(data.get("institutional_affiliation") or "")).strip(),
        "orcid": orcid if re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", orcid) else "",
        "photo": photo if PHOTO.match(photo) and "mystery" not in photo else "",
        "interests": shown,
        "offers": offers,
        "needs": needs,
        "opted_in": opted_in,
        "profile": commons.profile_url(username),
    }


def filled_in(card: dict) -> bool:
    """A photo, or anything in interests, offers or needs."""
    return bool(card.get("photo") or card.get("interests") or card.get("offers") or card.get("needs"))


def email_parts(address: str) -> Optional[list]:
    """["name", "example.edu"] for name@example.edu, or None."""
    if not address or address.count("@") != 1:
        return None
    local, domain = address.split("@")
    return [local, domain.lower()] if local and domain else None


STEM_SIGNALS = {"interests", "library", "group"}

# Religious studies, biblical studies, theology and the like: these profiles go to the very end of the directory,
# after empty profiles, new or not. Matched on interests, offers and needs (whole words, any case).
LAST_FIELDS = re.compile(
    r"\b(religio\w*|biblical|bibles?|theolog\w*|divinity|scriptur\w*|new testament|old testament|hebrew bible"
    r"|septuagint|patristic\w*|christian\w*|church\w*|lutheran\w*|catholic\w*|protestant\w*|evangelical\w*"
    r"|jewish|judaism|judaic\w*|islam\w*|qur'?an\w*|koran|buddhis\w*|hindu\w*|liturg\w*|homiletic\w*"
    r"|missiolog\w*|ministry|pastoral|hagiograph\w*|sacred texts?|spirituality|mysticism|esoter\w*"
    r"|demonolog\w*|heresiolog\w*|apocalyptic|kingdom of god|body of christ|hadiths?|ahadith|sunnah?|seerah|s[iī]rah?|prophet (?:muhammad|mohammed|mohammad)\w*"
    r"|gospels?|jesus|christolog\w*|ecclesiolog\w*|eschatolog\w*|apologetics|pauline|seminar(?:y|ies)|pastors?|clergy"
    r"|evangeli[sz]\w*|sacrament\w*|monastic\w*|monasticism|orthodox christian\w*|anglican\w*|methodis[mt]\w*"
    r"|pentecostal\w*|baptists?|mormon\w*|latter-day saints?|torah|talmud\w*|rabbi\w*|midrash\w*|mishna\w*"
    r"|halakh?a\w*|kabbal\w*|tanakh|vedas?|vedic|vedanta|upanishad\w*|bhagavad gita|dharma\w*|dhamma|sutras?|suttas?"
    r"|zen|theravada|mahayana|pali canon|sikh\w*|gurbani|guru granth|jain\w*|taois\w*|daois\w*|confucian\w*|shinto\w*"
    r"|bah[aá]'?[iíí]\w*|zoroastrian\w*|faith|spiritual\w*|pilgrimage\w*|goddess\w*|deity|deities|sacred"
    r"|tafs[iī]r|fiqh|shar[iī]'?ah?|sunni|shi'?a|shiite|qur[ʾ’']?[aā]n\w*|sufism|sufi)\b"
    r"|إسلام|الإسلامية|اللاهوت|الحديث|السنة النبوية|السيرة النبوية|التفسير|الفقه", re.I)


def listed_last(c: dict) -> bool:
    """True for religious studies, biblical studies, theology and similar interests (LAST_FIELDS)."""
    return any(LAST_FIELDS.search(str(i)) for i in (c.get("interests") or []) + (c.get("offers") or []) + (c.get("needs") or []))


def tier(c: dict) -> int:
    """0-7. STEM or education people first (STEM+ interests, or work in the Library, or in a STEMEd+ group):
    interests and a photo, then interests only, then a photo only. Then everyone else the same way.
    Then people with no photo and no interests. At the very end (7), religious studies, biblical studies, theology
    and similar (listed_last), whatever else their profile has."""
    if listed_last(c):
        return 7
    has_interests = bool(c.get("interests") or c.get("offers") or c.get("needs"))
    photo = bool(c.get("photo"))
    if not (has_interests or photo):
        return 6
    within = 0 if has_interests and photo else 1 if has_interests else 2
    stem = bool(STEM_SIGNALS & set(c.get("stemed") or []))
    return within if stem else 3 + within


def order(c: dict) -> tuple:
    """Sort key: tier, then newest members first."""
    return (tier(c), -c["joined"])


def collect(members: Iterable[dict], config: dict, read: Callable = commons.iter_profiles,
            old_photos: Optional[dict] = None, old_seen: Optional[dict] = None,
            today: Optional[str] = None, sources: Tuple = (None, None),
            old_stemed: Optional[dict] = None, old_email: Optional[dict] = None) -> Tuple[List[dict], dict]:
    """Cards from the members list. Each listed member's own profile is read for their photo only; when it
    doesn't answer, the photo from the last good copy (old_photos, username -> address) is kept.

    sources is (Library authors, STEMEd+ group ids) from stemed.fetch_sources; either may be None when it
    couldn't be read, and then people keep that signal from the last good copy (old_stemed, username -> list)."""
    library_authors, stemed_ids = sources
    old_stemed = old_stemed or {}
    old_email = old_email or {}
    records = list(members)
    old_photos = old_photos or {}
    # old_seen (username -> date or None) is None when there is no saved copy: then no one gets a date.
    joined = {str(r["username"]).lower(): i for i, r in enumerate(records)}
    counts = {"members": len(records)}
    listed = []
    for record in records:
        username = str(record["username"])
        reason = why_not(username, record, config)
        if reason:
            counts[reason] = counts.get(reason, 0) + 1
        else:
            listed.append(record)
    by_name = {str(r["username"]): r for r in listed}
    cards, unanswered = [], 0
    for username, status, data in read(list(by_name)):
        record = dict(by_name[username])
        groups, email = None, None
        if status == commons.OK:
            email = None if data.get("_email_unread") else data.get("_email", "")
            record["avatar"] = data.get("avatar")
            groups = data.get("groups") if isinstance(data.get("groups"), list) else None
        else:
            unanswered += 1
            record["avatar"] = old_photos.get(username.lower(), "")
        card = to_card(username, record, config)
        key = username.lower()
        card["joined"] = joined[key]
        card["email"] = email_parts(email) if email is not None else old_email.get(key)
        card["stemed"] = stemed.signals(card, by_name[username], groups, library_authors, stemed_ids, old_stemed.get(key))
        card["first_seen"] = (old_seen.get(key) if key in old_seen else today) if old_seen is not None else None
        cards.append(card)
    counts["no_interests"] = sum(1 for c in cards if not (c["interests"] or c["offers"] or c["needs"]))
    counts["offering"] = sum(1 for c in cards if c["offers"])
    counts["looking"] = sum(1 for c in cards if c["needs"])
    if unanswered:
        counts["photo_not_read"] = unanswered
    counts["stemed"] = sum(1 for c in cards if c["stemed"])
    counts["email"] = sum(1 for c in cards if c.get("email"))
    cards.sort(key=order)
    counts["listed"] = len(cards)
    return cards, counts


def load_data(path: Path = DATA) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"updated": None, "counts": {}, "people": []}


def refresh(path: Path = DATA, config: Optional[dict] = None, list_members: Callable = commons.list_members,
            read: Callable = commons.iter_profiles, now: Optional[dt.datetime] = None,
            force: bool = False, sources: Optional[Callable] = None) -> Tuple[bool, str]:
    """Update the saved copy from the Profiles API. Returns (changed, message)."""
    config = config or load_config()
    old = load_data(path)
    try:
        members = list_members()
    except RuntimeError as exc:
        return False, f"Kept the last good copy: {exc}."
    old_photos = {p["username"].lower(): p.get("photo", "") for p in old["people"]}
    old_seen = {p["username"].lower(): p.get("first_seen") for p in old["people"]} if old["people"] else None
    now = now or dt.datetime.now(dt.timezone.utc)
    old_stemed = {p["username"].lower(): p.get("stemed") or [] for p in old["people"]}
    old_email = {p["username"].lower(): p.get("email") for p in old["people"]}
    cards, counts = collect(members, config, read, old_photos, old_seen, now.strftime("%Y-%m-%d"),
                            (sources or stemed.fetch_sources)(), old_stemed, old_email)
    if old["people"] and not force and len(cards) < MIN_KEPT * len(old["people"]):
        return False, (f"Kept the last good copy: this read found {len(cards)} cards, under half of the "
                       f"{len(old['people'])} saved. Check Commons, then run again with --force if this is right.")
    new = {"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "counts": counts, "people": cards}
    if new["people"] == old["people"] and new["counts"] == old.get("counts"):
        return False, f"No change: {counts['listed']} of {counts['members']} members listed."
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    skipped = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in counts.items()
                        if k in ("not_opted_in", "excluded"))
    note = (f" {counts['photo_not_read']} profiles didn't answer, so their photos are from the last copy."
            if counts.get("photo_not_read") else "")
    return True, (f"Updated: {counts['listed']} of {counts['members']} members listed, "
                  f"{counts.get('no_interests', 0)} of them without interests yet (not listed: {skipped or 'none'}).{note}")
