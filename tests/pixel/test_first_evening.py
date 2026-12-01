import unittest

from bunker.pixel.campaign import Campaign


class FirstEvening(unittest.TestCase):
    def test_random_term_invitations_have_real_replies_and_persistent_choices(self):
        hosts, guests, replies = set(), set(), set()
        for seed in range(32):
            game = Campaign(seed, opening="seed", profiles="varied", map_version=3)
            dinner = game.data["dinner"]
            host, guest = dinner["host"], dinner["guest"]
            self.assertIn(guest, game.people[host]["trust"])
            invite = next(e for e in game.data["log"] if e["id"] == dinner["invite"])
            response = next(e for e in game.data["log"] if e["id"] == dinner["reason"])
            self.assertEqual((response["from"], response["to"], response["because"]), (guest, host, invite["id"]))
            self.assertEqual((dinner["state"] == "accepted"), any(m["source"] == response["id"] and m["tag"] == "meal_accept" for m in game.people[host]["memory"]))
            self.assertEqual(dinner, Campaign.restore(game.dump()).data["dinner"])
            hosts.add(host)
            guests.add(guest)
            replies.add(dinner["state"])
        self.assertGreater(len(hosts), 3)
        self.assertGreater(len(guests), 3)
        self.assertEqual(replies, {"accepted", "declined"})

    def test_mayor_can_ask_both_participants_but_a_third_party_cannot_report_their_plan(self):
        for seed in (0, 4):
            game = Campaign(seed, opening="seed", profiles="varied", map_version=3)
            dinner = game.data["dinner"]
            people = (dinner["host"], dinner["guest"], "陈冬")
            for name in people:
                game.act(dict(type="letter", to=name, text="今晚约了谁吃饭？"))
            game.act(dict(type="advance", target="shift"))
            letters = {e["from"]: e for e in game.data["log"] if e.get("replyTo")}
            for name in people[:2]:
                self.assertEqual(letters[name].get("because"), dinner["reason"])
                self.assertIn("答应" if dinner["state"] == "accepted" else "婉拒", letters[name]["text"])
            self.assertNotIn("because", letters["陈冬"])
            self.assertNotIn(dinner["host"], letters["陈冬"]["text"])

    def test_named_walkthrough_keeps_the_original_plan(self):
        game = Campaign(18, opening="routine", map_version=3)
        self.assertEqual((game.data["dinner"]["host"], game.data["dinner"]["guest"]), ("周梨", "阿岚"))
