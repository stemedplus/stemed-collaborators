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

    def test_topics_outside_stem_education_are_left_off_unless_offered_or_needed(self):
        net = network.build_network([card(0, ["Geophysics"], offers=["qualitative coding"]), card(1, ["Geology"]), card(2, ["Geology"])])
        labels = [t["label"] for t in net["topics"]]
        self.assertIn("Geology", labels)
        self.assertIn("qualitative coding", labels)
        self.assertNotIn("Geophysics", labels)

    def test_similar_words_link_topics(self):
        net = network.build_network([card(0, ["Environmental education"]), card(1, ["Environmental education"]),
                                     card(2, ["Environmental education policy"]), card(3, ["Environmental education policy"])])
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

    def test_one_letter_typos_are_grouped(self):
        net = network.build_network([card(0, ["artificial intelligence (AI)"]), card(1, ["Artificial intelligence"]),
                                     card(2, ["Artifical Intelligence (AI)"])])
        self.assertEqual(len(net["topics"]), 1)
        self.assertEqual(len(net["topics"][0]["ids"]), 3)

    def test_short_words_one_letter_apart_stay_apart(self):
        self.assertFalse(network.edits1("ecology", "biology"))
        net = network.build_network([card(0, ["Biology"]), card(1, ["Biology"]), card(2, ["Ecology"]), card(3, ["Ecology"])])
        self.assertEqual(len(net["topics"]), 2)

    def test_topics_outside_stem_education_are_left_off(self):
        cards = [card(i, ["Jewish studies", "Literary theory", "Digital humanities", "Science education"]) for i in range(2)]
        net = network.build_network(cards)
        self.assertEqual([t["label"] for t in net["topics"]], ["Science education"])

    def test_config_can_add_words_and_leave_out_topics(self):
        cards = [card(i, ["Architecture", "Science education", "Assessment"]) for i in range(2)]
        net = network.build_network(cards, extra_words=["architecture"], leave_out=["Assessment"])
        self.assertEqual(sorted(t["label"] for t in net["topics"]), ["Architecture", "Science education"])

    def test_a_stem_education_topic_listed_once_is_on_the_map(self):
        net = network.build_network([card(0, ["Agricultural Education"]), card(1, ["Education"]), card(2, ["Education"])])
        labels = [t["label"] for t in net["topics"]]
        self.assertIn("Agricultural Education", labels)
        self.assertEqual(net["links"][0][3], "words")   # linked to Education by its words

    def test_agriculture_and_agricultural_are_one_word(self):
        self.assertEqual(network.words("Agricultural education"), network.words("agriculture education"))

    def test_science_in_another_field_is_not_stem_education(self):
        cards = [card(0, ["Political Science", "science fiction studies", "Medical humanities", "History of science",
                          "Pedagogy of literature", "Philosophy of Education", "Soil Science", "Physics", "Statistics",
                          "Private equity", "Equity in STEM"])]
        labels = sorted(t["label"] for t in network.build_network(cards)["topics"])
        self.assertEqual(labels, ["Equity in STEM", "Pedagogy of literature", "Philosophy of Education", "Physics", "Soil Science", "Statistics"])

    def test_kept_topics_stay_whatever_their_words(self):
        cards = [card(0, ["Environmental Humanities", "Literary theory", "Roman history"])]
        self.assertEqual([t["label"] for t in network.build_network(cards)["topics"]], ["Environmental Humanities"])
        net = network.build_network(cards, keep=["Roman history"])
        self.assertEqual(sorted(t["label"] for t in net["topics"]), ["Environmental Humanities", "Roman history"])

    def test_oer_is_open_educational_resources_and_linked_to_open_science(self):
        self.assertEqual(network.words("OER"), network.words("Open Educational Resources"))
        net = network.build_network([card(0, ["oer"]), card(1, ["oer"]), card(2, ["Open Science"])])
        labels = [t["label"] for t in net["topics"]]
        self.assertEqual(labels, ["Open educational resources (OER)", "Open Science"])
        self.assertEqual(net["links"], [[0, 1, 0.5, "words"]])


if __name__ == "__main__":
    unittest.main()


class PopularTests(unittest.TestCase):
    def topics(self):
        from stemed_collaborators import build
        cards = ([card(i, ["Digital humanities"]) for i in range(5)] + [card(10 + i, ["Quantum mechanics"]) for i in range(2)]
                 + [card(20, ["Artificial intelligence (AI)"]), card(21, ["Artifical Intelligence (AI)"])]
                 + [card(30 + i, ["Environment Science"]) for i in range(2)] + [card(40, ["Geology"])])
        return build, network.all_topics(cards)

    def test_only_stemed_topics_listed_by_two_or_more(self):
        build, topics = self.topics()
        labels = [t["label"] for t in build.popular_topics(topics, {})]
        self.assertNotIn("Quantum mechanics", labels)       # a Physics subfield: counted under Physics in Browse
        self.assertEqual(len([l for l in labels if "ntelligence" in l]), 1)   # spellings grouped
        self.assertNotIn("Digital humanities", labels)      # the most listed, but not STEMEd+
        self.assertNotIn("Geology", labels)                 # only one person

    def test_settings_add_or_leave_out_topics(self):
        build, topics = self.topics()
        labels = [t["label"] for t in build.popular_topics(topics, {"popular_keep": ["environment science"],
                                                                  "popular_leave_out": ["Quantum mechanics"]})]
        self.assertIn("Environment Science", labels)
        self.assertNotIn("Quantum mechanics", labels)
