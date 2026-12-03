import unittest

from stemed_collaborators import commons, directory

ABOUT = """
<!-- about user -->
  <p>I study science teaching.</p><p class="email-line">Email: ana.ruiz@State.edu.</p>
<!-- title of page -->
  <title hx-swap-oob="true">Profile for Ana</title>
  <a href="mailto:not-this@example.org">x</a>
"""


class Email(unittest.TestCase):
    def test_reads_only_the_about_part(self):
        self.assertEqual(commons.email_from_about(ABOUT), "ana.ruiz@State.edu")

    def test_at_spelled_out_and_mailto(self):
        self.assertEqual(commons.email_from_about("<p>Reach me: bo (at) lake.edu</p>"), "bo@lake.edu")
        self.assertEqual(commons.email_from_about('<p><a href="mailto:cy%40x.org">Write</a></p>'), "cy@x.org")
        self.assertEqual(commons.email_from_about("<p>No address here.</p>"), "")

    def test_card_keeps_parts_and_old_value_when_unread(self):
        members = [{"username": "ana", "name": "Ana Ruiz", "academic_interests": []},
                   {"username": "bo", "name": "Bo Lee", "academic_interests": []}]
        data = {"ana": {"username": "ana", "_email": "ana.ruiz@State.edu"}, "bo": {"username": "bo", "_email_unread": True}}
        read = lambda names: ((n, commons.OK, data[n]) for n in names)
        cfg = {"listing": {"opt_in_required": False, "exclude": []}}
        cards, counts = directory.collect(members, cfg, read, old_email={"bo": ["bo", "lake.edu"]})
        by = {c["username"]: c for c in cards}
        self.assertEqual(by["ana"]["email"], ["ana.ruiz", "state.edu"])
        self.assertEqual(by["bo"]["email"], ["bo", "lake.edu"])     # About didn't answer: last copy kept
        self.assertEqual(counts["email"], 2)

    def test_fetch_email_statuses(self):
        self.assertEqual(commons.fetch_email("ana", lambda u, **k: (200, ABOUT)), ("ok", "ana.ruiz@State.edu"))
        self.assertEqual(commons.fetch_email("ana", lambda u, **k: (503, "")), ("unavailable", ""))


if __name__ == "__main__":
    unittest.main()
