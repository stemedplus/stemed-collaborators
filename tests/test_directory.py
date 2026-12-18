import json
import tempfile
import unittest
from pathlib import Path

from stemed_collaborators import build, commons, directory

PROFILES = {
    "ana": {"username": "ana", "name": "Ana  Ruiz", "institutional_affiliation": "State U", "orcid": "0000-0001-2345-678X",
            "avatar": "https://hcommons.org/avatars/ana.jpg",
            "academic_interests": [{"id": 1, "text": "Science identity"}, {"id": 2, "text": "Open to collaboration"},
                                   {"id": 3, "text": "qualitative interviews"}]},
    "ben.k": {"username": "ben.k", "name": "Ben K", "academic_interests": [{"id": 4, "text": "psychometrics"}]},
    "cy": {"username": "cy", "name": "Cy", "academic_interests": []},
    "dee": {"username": "dee", "name": "Dee", "academic_interests": [{"id": 5, "text": "open to collaboration"}]},
    "eve@example.org": {"username": "eve@example.org", "name": "Eve", "academic_interests": []},
}


def listed(name):
    """A members-list record: the profile without its photo, as the list API returns it."""
    record = {k: v for k, v in PROFILES[name].items() if k != "avatar"}
    record["url"] = "http://stemedplus.profile.hcommons.org/api/v1/members/" + name + "/"
    return record


NEXT = "http://stemedplus.profile.hcommons.org/api/v1/members/?cursor=cD01OTA1MA%3D%3D"
LIST1 = {"next": NEXT, "previous": None, "results": [listed("ana"), listed("ben.k"), listed("cy")]}
LIST2 = {"next": None, "previous": commons.MEMBERS, "results": [listed("eve@example.org"), listed("dee"), listed("ana")]}


def fake_get(url, accept="application/json", timeout=20):
    if url == commons.MEMBERS:
        return 200, json.dumps(LIST1)
    if url == "https://stemedplus.profile.hcommons.org/api/v1/members/?cursor=cD01OTA1MA%3D%3D":
        return 200, json.dumps(LIST2)
    if url.startswith("http://"):
        raise AssertionError("asked for an http:// address: " + url)
    name = commons.urllib.parse.unquote(url.rstrip("/").split("/")[-1])
    return (200, json.dumps(PROFILES[name])) if name in PROFILES else (404, "")


def read(names):
    return commons.iter_profiles(names, get=fake_get, workers=2)


def members(*names):
    return [listed(n) for n in names]


def config(required=False, exclude=()):
    return {
            "listing": {"opt_in_required": required, "opt_in_interest": "open to collaboration", "exclude": list(exclude)}}


class MembersList(unittest.TestCase):
    def test_reads_every_page_on_https_once_per_member(self):
        found = commons.list_members(get=fake_get, pause=0)
        self.assertEqual([m["username"] for m in found], ["ana", "ben.k", "cy", "eve@example.org", "dee"])

    def test_unusual_usernames_are_quoted(self):
        self.assertEqual(commons.profile_url("eve@example.org"),
                         "https://stemedplus.profile.hcommons.org/members/eve%40example.org/")

    def test_a_failed_page_is_an_error_not_a_short_list(self):
        def get(url, accept=None):
            return (200, json.dumps(LIST1)) if url == commons.MEMBERS else (503, "")
        with self.assertRaises(RuntimeError):
            commons.list_members(get=get, pause=0)

    def test_repeating_next_link_is_an_error(self):
        loop = {"next": commons.MEMBERS, "results": [listed("ana")]}
        with self.assertRaises(RuntimeError):
            commons.list_members(get=lambda u, accept=None: (200, json.dumps(loop)), pause=0)

    def test_empty_or_changed_list_is_an_error(self):
        for body in ({"next": None, "results": []}, {"detail": "Authentication credentials were not provided."}):
            with self.assertRaises(RuntimeError):
                commons.list_members(get=lambda u, accept=None, b=body: (200, json.dumps(b)), pause=0)


class Cards(unittest.TestCase):
    def names(self, cfg):
        cards, counts = directory.collect(members("ana", "ben.k", "cy", "dee"), cfg, read)
        return [c["username"] for c in cards], cards, counts

    def test_everyone_gets_a_card_with_or_without_interests(self):
        names, cards, counts = self.names(config())
        # Interests and a photo (ana), then interests only (ben.k), then empty profiles (dee, cy), newest first.
        self.assertEqual(names, ["ana", "ben.k", "dee", "cy"])
        self.assertEqual((counts["members"], counts["listed"], counts["no_interests"]), (4, 4, 2))
        by = {c["username"]: c for c in cards}
        self.assertEqual(by["cy"]["interests"], [])
        self.assertEqual(by["dee"]["interests"], [])       # only the opt-in interest, which is hidden
        ana = by["ana"]
        self.assertEqual(ana["interests"], ["Science identity", "qualitative interviews"])   # opt-in tag hidden
        self.assertEqual(ana["name"], "Ana Ruiz")
        self.assertTrue(ana["opted_in"])
        self.assertEqual(ana["orcid"], "0000-0001-2345-678X")
        self.assertEqual(ana["photo"], "https://hcommons.org/avatars/ana.jpg")   # from her own profile

    def test_photo_kept_from_last_copy_when_profile_does_not_answer(self):
        down = lambda names: ((n, commons.UNAVAILABLE, None) for n in names)
        cards, counts = directory.collect(members("ana", "ben.k"), config(), down,
                                          {"ana": "https://hcommons.org/avatars/ana-old.jpg"})
        self.assertEqual({c["username"]: c["photo"] for c in cards}, {"ana": "https://hcommons.org/avatars/ana-old.jpg", "ben.k": ""})
        self.assertEqual(counts["photo_not_read"], 2)

    def test_opt_in_required(self):
        names, _, _ = self.names(config(required=True))
        self.assertEqual(names, ["ana", "dee"])

    def test_exclude(self):
        names, _, _ = self.names(config(exclude=["ANA"]))
        self.assertEqual(names, ["ben.k", "dee", "cy"])


class Refresh(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "data.json"

    def run_refresh(self, **kw):
        return directory.refresh(self.tmp, config(), list_members=lambda: members("ana", "ben.k", "cy", "dee"), read=read, sources=lambda: (None, None), **kw)

    def test_writes_then_no_change(self):
        changed, msg = self.run_refresh()
        self.assertTrue(changed, msg)
        self.assertEqual(len(json.loads(self.tmp.read_text())["people"]), 4)
        changed, msg = self.run_refresh()
        self.assertFalse(changed)
        self.assertIn("No change", msg)

    def test_keeps_last_copy_when_members_list_fails(self):
        self.run_refresh()
        def broken():
            raise RuntimeError("members list answered 503")
        changed, msg = directory.refresh(self.tmp, config(), list_members=broken, read=read, sources=lambda: (None, None))
        self.assertFalse(changed)
        self.assertIn("Kept the last good copy", msg)

    def test_keeps_last_copy_when_cards_drop_by_half(self):
        self.run_refresh()
        changed, msg = directory.refresh(self.tmp, config(), list_members=lambda: members("cy"), read=read, sources=lambda: (None, None))
        self.assertFalse(changed)
        self.assertEqual(len(json.loads(self.tmp.read_text())["people"]), 4)

    def test_empty_cache_first_run_writes_cards(self):
        # The workflow keeps the last good copy in the Actions cache; on a first run there is none.
        self.assertFalse(self.tmp.exists())
        changed, msg = self.run_refresh()
        self.assertTrue(changed, msg)
        self.assertEqual(len(json.loads(self.tmp.read_text())["people"]), 4)

    def test_first_seen_dates_only_for_people_new_since_the_last_copy(self):
        import datetime as dt
        day1, day2 = dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc), dt.datetime(2026, 12, 2, tzinfo=dt.timezone.utc)
        directory.refresh(self.tmp, config(), list_members=lambda: members("ana", "ben.k"), read=read, sources=lambda: (None, None), now=day1)
        first = {p["username"]: p for p in json.loads(self.tmp.read_text())["people"]}
        self.assertEqual({u: p["first_seen"] for u, p in first.items()}, {"ana": None, "ben.k": None})  # no saved copy yet
        self.assertEqual((first["ana"]["joined"], first["ben.k"]["joined"]), (0, 1))
        directory.refresh(self.tmp, config(), list_members=lambda: members("ana", "ben.k", "cy", "dee"), read=read, sources=lambda: (None, None), now=day2)
        people = json.loads(self.tmp.read_text())["people"]
        self.assertEqual({p["username"]: p["first_seen"] for p in people},
                         {"ana": None, "ben.k": None, "cy": "2026-12-02", "dee": "2026-12-02"})
        directory.refresh(self.tmp, config(), list_members=lambda: members("ana", "ben.k", "cy", "dee"), read=read, sources=lambda: (None, None),
                          now=day2 + dt.timedelta(days=5))
        kept = {p["username"]: p["first_seen"] for p in json.loads(self.tmp.read_text())["people"]}
        self.assertEqual(kept["cy"], "2026-12-02")   # the first date is kept, not moved forward

    def test_empty_cache_and_commons_down_writes_nothing(self):
        def broken():
            raise RuntimeError("members list answered 503")
        changed, _ = directory.refresh(self.tmp, config(), list_members=broken, read=read, sources=lambda: (None, None))
        self.assertFalse(changed)
        self.assertFalse(self.tmp.exists())


class Page(unittest.TestCase):
    def test_build_without_saved_cards(self):
        # Empty Actions cache and Commons down: the page still builds, with no people cards.
        missing = Path(tempfile.mkdtemp()) / "data" / "collaborators.json"
        out = Path(tempfile.mkdtemp())
        payload = build.build(out, config(), directory.load_data(missing))
        self.assertEqual(payload["people"], [])
        self.assertNotIn(build.MARK, (out / "index.html").read_text())

    def test_build_puts_cards_in_the_page(self):
        cards, counts = directory.collect(members("ana", "ben.k"), config(), read)
        out = Path(tempfile.mkdtemp())
        payload = build.build(out, config(), {"updated": "2026-11-16T00:00:00Z", "counts": counts, "people": cards})
        html = (out / "index.html").read_text()
        self.assertNotIn(build.MARK, html)
        self.assertIn('"preview":true', html)
        self.assertIn("Science identity", html)
        self.assertIn("Add your interests", html)
        self.assertTrue(payload["preview"])
        self.assertTrue((out / "stemedplus-theme.css").exists())


if __name__ == "__main__":
    unittest.main()


class Organizations(unittest.TestCase):
    def test_stemedplus_card_is_valid(self):
        orgs = build.load_organizations()
        self.assertEqual(orgs[0]["name"], "STEMEd+ Commons")
        self.assertEqual(orgs[0]["contact"], "https://stemedplus.org/contact-us/")

    def test_required_fields(self):
        path = Path(tempfile.mkdtemp()) / "orgs.json"
        path.write_text(json.dumps({"organizations": [{"name": "X", "contact": "https://x.org/"}]}))
        with self.assertRaises(SystemExit):
            build.load_organizations(path)

    def test_contact_must_be_https(self):
        path = Path(tempfile.mkdtemp()) / "orgs.json"
        path.write_text(json.dumps({"organizations": [{"name": "X", "summary": "s", "contact": "mailto:a@b.org"}]}))
        with self.assertRaises(SystemExit):
            build.load_organizations(path)


class OrganizationLead(unittest.TestCase):
    def test_lead_is_optional_and_kept(self):
        path = Path(tempfile.mkdtemp()) / "orgs.json"
        path.write_text(json.dumps({"organizations": [
            {"name": "X", "lead": " Pat Lee ", "summary": "s", "contact": "https://x.org/"},
            {"name": "Y", "summary": "s", "contact": "https://y.org/"}]}))
        orgs = build.load_organizations(path)
        self.assertEqual([o["lead"] for o in orgs], ["Pat Lee", ""])


class OfferAndNeed(unittest.TestCase):
    def test_prefixes_become_offers_and_needs(self):
        plain, offers, needs = directory.split_interests([
            "Science identity", "Offer: psychometrics", "offering - Rasch modeling", "Can offer: K-12 sites",
            "Need: partner schools", "Looking for: co-PI", "SEEKING: evaluator"])
        self.assertEqual(plain, ["Science identity"])
        self.assertEqual(offers, ["psychometrics", "Rasch modeling", "K-12 sites"])
        self.assertEqual(needs, ["partner schools", "co-PI", "evaluator"])

    def test_ordinary_interests_are_left_alone(self):
        items = ["Needs assessment", "Needs-based design", "Offer:", "Creative writing: poetry", "Offerings in music"]
        self.assertEqual(directory.split_interests(items), (items, [], []))

    def test_card_and_counts(self):
        record = {"username": "zed", "name": "Zed", "academic_interests": [
            {"id": 1, "text": "Offer: qualitative coding"}, {"id": 2, "text": "Need: K-12 partner schools"}]}
        cards, counts = directory.collect([record], config(), lambda names: ((n, commons.UNAVAILABLE, None) for n in names))
        self.assertEqual((cards[0]["interests"], cards[0]["offers"], cards[0]["needs"]),
                         ([], ["qualitative coding"], ["K-12 partner schools"]))
        self.assertEqual((counts["no_interests"], counts["offering"], counts["looking"]), (0, 1, 1))


class OrganizationOffers(unittest.TestCase):
    def test_offer_and_need_tags_are_split_for_organizations(self):
        path = Path(tempfile.mkdtemp()) / "orgs.json"
        path.write_text(json.dumps({"organizations": [{"name": "X", "summary": "s", "contact": "https://x.org/",
            "interests": ["open science", "Offer: field sites", "Need: evaluator"]}]}))
        o = build.load_organizations(path)[0]
        self.assertEqual((o["interests"], o["offers"], o["needs"]), (["open science"], ["field sites"], ["evaluator"]))

    def test_stemedplus_card_offers(self):
        o = build.load_organizations()[0]
        self.assertIn("open repository with DOIs", o["offers"])
        self.assertNotIn("Offer: shared tools", o["interests"])


class Feeds(unittest.TestCase):
    def test_build_writes_json_and_rss(self):
        import xml.etree.ElementTree as ET
        out = Path(tempfile.mkdtemp())
        cards, counts = directory.collect(members("ana", "ben.k"), config(), read)
        build.build(out, config(), {"updated": "2026-11-25T10:00:00Z", "counts": counts, "people": cards})
        data = json.loads((out / "collaborators.json").read_text())
        self.assertEqual([p["username"] for p in data["people"]], ["ana", "ben.k"])
        self.assertEqual(set(data["people"][0]), set(build.PEOPLE_FIELDS))
        self.assertTrue(data["organizations"])
        rss = ET.parse(out / "feeds" / "organizations.xml").getroot()
        titles = [i.findtext("title") for i in rss.iter("item")]
        self.assertIn("STEMEd+ Commons", titles)
        self.assertIn("2026", rss.find("channel/item/pubDate").text)
        page = (out / "index.html").read_text()
        self.assertIn('href="feeds/organizations.xml"', page)

    def test_added_must_be_a_date(self):
        path = Path(tempfile.mkdtemp()) / "orgs.json"
        path.write_text(json.dumps({"organizations": [{"name": "X", "summary": "s", "contact": "https://x.org/", "added": "soon"}]}))
        with self.assertRaises(SystemExit):
            build.load_organizations(path)
