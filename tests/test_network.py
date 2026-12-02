import unittest

from stemed_collaborators import network


def card(i, interests=(), offers=(), needs=()):
    return {"id": "p%d" % i, "interests": list(interests), "offers": list(offers), "needs": list(needs)}


class NetworkTests(unittest.TestCase):
    def test_spellings_of_one_topic_are_grouped(self):
        net = network.build_network([card(0, ["Science Teachers"]), card(1, ["science teacher"]), card(2, ["Science teachers (K-12)"])])
        self.assertEqual(len(net["topics"]), 1)
        self.assertEqual(net["topics"][0]["ids"], ["p0", "p1", "p2"])
        self.assertEqual(net["topics"][0]["label"], "Science Teachers")

    def test_topics_listed_once_are_left_off_unless_offered_or_needed(self):
        net = network.build_network([card(0, ["Papyrology"], offers=["qualitative coding"]), card(1, ["Geology"]), card(2, ["Geology"])])
        labels = [t["label"] for t in net["topics"]]
        self.assertIn("Geology", labels)
        self.assertIn("qualitative coding", labels)
        self.assertNotIn("Papyrology", labels)

    def test_similar_words_link_topics(self):
        net = network.build_network([card(0, ["New media"]), card(1, ["New media"]), card(2, ["New media literacy"]), card(3, ["New media literacy"])])
        self.assertEqual(len(net["topics"]), 2)
        self.assertEqual(net["links"], [[0, 1, 0.67, "words"]])

    def test_topics_shared_by_two_people_are_linked(self):
        net = network.build_network([card(0, ["Geology", "Teacher education"]), card(1, ["Geology", "Teacher education"])])
        self.assertEqual(net["links"][0][3], "people")

    def test_a_need_is_matched_with_a_similar_offer(self):
        net = network.build_network([card(0, needs=["K-12 partner schools"]), card(1, offers=["partner schools"]),
                                     card(2, offers=["psychometrics"])])
        self.assertEqual(net["matches"], [["p0", "K-12 partner schools", "p1", "partner schools"]])

    def test_no_match_with_yourself(self):
        net = network.build_network([card(0, offers=["field sites"], needs=["field sites"])])
        self.assertEqual(net["matches"], [])

    def test_words_drop_filler_and_plurals(self):
        self.assertEqual(network.words("Studies of Science Identities"), frozenset({"science", "identity"}))
        self.assertEqual(network.words("Artificial intelligence (AI)"), frozenset({"artificial", "intelligence"}))
        self.assertEqual(network.words("AI"), network.words("Artificial intelligence"))
        self.assertEqual(network.words("Math Education"), network.words("Mathematics education"))


if __name__ == "__main__":
    unittest.main()
