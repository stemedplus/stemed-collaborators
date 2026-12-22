import json
import unittest

from stemed_collaborators import commons, directory, stemed

LIB = {"works": [{"t": "A paper", "a": [["Ruiz", "Ana M."], ["Other", "Person"]]}]}
GROUPS = {"groups": [{"id": 1005471, "name": "Earth in Common"}]}


def get(url, accept="application/json", timeout=30):
    return {stemed.LIBRARY: (200, json.dumps(LIB)), stemed.GROUPS: (200, json.dumps(GROUPS))}.get(url, (503, ""))


class Signals(unittest.TestCase):
    def test_sources(self):
        authors, ids = stemed.fetch_sources(get)
        self.assertEqual(ids, {1005471})
        self.assertEqual(authors, [[["Ruiz", "Ana M."], ["Other", "Person"]]])
        self.assertEqual(stemed.fetch_sources(lambda u, **k: (503, "")), (None, None))

    def test_library_needs_family_and_first_initial(self):
        authors, _ = stemed.fetch_sources(get)
        self.assertTrue(stemed.in_library({"first_name": "Ana", "last_name": "Ruíz"}, authors))
        self.assertFalse(stemed.in_library({"first_name": "Bea", "last_name": "Ruiz"}, authors))
        self.assertTrue(stemed.in_library({"name": "Dr Ana  Ruiz"}, authors))
        self.assertFalse(stemed.in_library({"first_name": "Alma", "last_name": "Ruiz"}, authors))   # same initial only
        self.assertTrue(stemed.in_library({"first_name": "A.", "last_name": "Ruiz"}, authors))      # initial only
        self.assertTrue(stemed.same_given("chris", "christopher"))

    def test_stem_interests(self):
        for yes in ("Geoscience education", "DBER", "teacher learning", "Active learning", "K-12 outreach", "STEM",
                    "Machine learning", "Deep learning", "AI ethics", "Computer science", "Quantum optics",
                    "Organic chemistry", "Statistics", "Climate change", "Genomics", "Civil engineering", "LLM",
                    "programming", "Human-Computer Interaction", "GIS", "Calculus", "Data visualization"):
            self.assertTrue(stemed.stem_interest(yes), yes)
        for no in ("Scholarly communication", "Medieval literature", "Opera", "Lifelong learning", "Technology and culture",
                   "Digital humanities"):
            self.assertFalse(stemed.stem_interest(no), no)

    def test_all_four_and_unread_sources_keep_old(self):
        card = {"interests": ["chemistry education"], "offers": ["coding help"], "needs": []}
        record = {"first_name": "Ana", "last_name": "Ruiz"}
        authors, ids = stemed.fetch_sources(get)
        self.assertEqual(stemed.signals(card, record, [{"id": 1005471}], authors, ids),
                         ["library", "group", "interests", "offer_need"])
        self.assertEqual(stemed.signals({"interests": [], "offers": [], "needs": []}, record, None, None, None,
                                        old=["library", "group"]), ["library", "group"])

    def test_most_stemed_first_in_cards(self):
        members = [
            {"username": "old", "name": "Old Hand", "first_name": "Ana", "last_name": "Ruiz",
             "academic_interests": [{"text": "science education"}]},
            {"username": "new", "name": "New Person", "academic_interests": [{"text": "psychometrics"}]},
            {"username": "empty", "name": "Empty Profile", "academic_interests": []},
        ]
        profiles = {"old": {"username": "old", "groups": [{"id": 1005471}]}, "new": {"username": "new", "groups": []},
                    "empty": {"username": "empty", "groups": []}}
        read = lambda names: ((n, commons.OK, profiles[n]) for n in names)
        cfg = {"listing": {"opt_in_required": False, "exclude": []}}
        cards, counts = directory.collect(members, cfg, read, sources=stemed.fetch_sources(get))
        self.assertEqual([c["username"] for c in cards], ["old", "new", "empty"])
        self.assertEqual(cards[0]["stemed"], ["library", "group", "interests"])
        self.assertEqual(counts["stemed"], 1)



class Order(unittest.TestCase):
    def test_stem_people_first_then_others_then_empty(self):
        def c(name, joined, stemed_, interests=(), offers=(), photo=""):
            return {"username": name, "joined": joined, "stemed": list(stemed_), "interests": list(interests),
                    "offers": list(offers), "needs": [], "photo": photo}
        pic = "https://x/p.jpg"
        cards = [
            c("empty_new", 20, []),
            c("lib_empty", 19, ["library"]),
            c("other_photo", 18, [], photo=pic),
            c("other_int", 17, [], ["Roman history"]),
            c("other_both", 16, [], ["Roman history"], photo=pic),
            c("other_offer_both", 15, ["offer_need"], [], ["editing"], photo=pic),
            c("lib_photo", 14, ["library"], photo=pic),
            c("stem_int_old", 1, ["interests"], ["physics"]),
            c("stem_int_new", 13, ["interests"], ["physics"]),
            c("group_both", 2, ["group"], ["Roman history"], photo=pic),
            c("stem_both", 3, ["interests", "offer_need"], ["physics"], ["coding"], photo=pic),
        ]
        cards.sort(key=directory.order)
        self.assertEqual([x["username"] for x in cards], [
            "stem_both", "group_both",          # STEM: interests and photo
            "stem_int_new", "stem_int_old",     # STEM: interests only, newest first
            "lib_photo",                        # STEM: photo only
            "other_both", "other_offer_both",   # others: interests and photo, newest first
            "other_int", "other_photo",         # others: interests only, then photo only
            "empty_new", "lib_empty",           # no photo, no interests
        ])

    def test_religious_studies_go_to_the_very_end_even_when_new(self):
        pic = "https://example.org/a.jpg"
        cards = [
            {"username": "bible_new", "joined": 99, "photo": pic, "interests": ["Biblical Hebrew", "physics education"],
             "offers": [], "needs": [], "stemed": ["interests"]},
            {"username": "empty", "joined": 1, "photo": "", "interests": [], "offers": [], "needs": [], "stemed": []},
            {"username": "theology", "joined": 50, "photo": "", "interests": [], "offers": ["Public Theology"],
             "needs": [], "stemed": []},
            {"username": "history", "joined": 2, "photo": "", "interests": ["Roman history"], "offers": [], "needs": [],
             "stemed": []},
        ]
        cards.sort(key=directory.order)
        self.assertEqual([x["username"] for x in cards], ["history", "empty", "bible_new", "theology"])
        for words in ["Religious studies", "Jewish thought", "Islamic law", "Comparative Religion", "Septuagint",
                      "Transitional Ministry", "الدراسات الإسلامية", "Hadith studies", "Prophet Muhammad", "Sunnah",
                      "Islamic Intellectual History Qurʾān", "علوم الحديث", "Gospel of Mark", "Talmud",
                      "Rabbinic literature", "Vedanta", "Zen Buddhism", "Sikh studies", "Daoism", "Hindu studies",
                      "Science and faith", "Kabbalah"]:
            self.assertTrue(directory.listed_last({"interests": [words]}), words)
        for words in ["Physics education", "Data science", "Bibliometrics", "Mathematics"]:
            self.assertFalse(directory.listed_last({"interests": [words]}), words)


class Browse(unittest.TestCase):
    def test_like_terms_count_as_one_discipline_and_topics_come_in_order(self):
        from stemed_collaborators import fields
        cards = []
        for words in (["Geology"], ["Earth science", "geoscience education"], ["Geosciences"], ["Teacher education"]):
            c = {"interests": words, "offers": [], "needs": []}
            c["fd"], c["ft"] = fields.tag(c)
            cards.append(c)
        b = fields.browse(cards)
        earth = [d for d in b["disciplines"] if d["id"] == "earth_science"]
        self.assertEqual(earth[0]["n"], 3)
        self.assertEqual([t["id"] for t in b["topics"]], ["formal_education", "informal_education",
                                                          "identity_equity_belonging", "assessment_evaluation_research"])
        self.assertGreaterEqual(b["topics"][0]["n"], 1)
        self.assertTrue(fields.covered("Geoscience"))
        self.assertFalse(fields.covered("Digital humanities"))


if __name__ == "__main__":
    unittest.main()
