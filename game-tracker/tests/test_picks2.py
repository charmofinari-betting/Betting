import unittest

import picks2

V = {"tennis_tours": ["Challenger"], "league_aliases": {"LaLiga EA": "LaLiga"},
     "league_sport": {"LaLiga": "Football", "Euroleague": "Basketball"}, "team_aliases": {}}
# Picks 2.0 rows: A ID .. N Note
EXISTING = [["P-0007", "", "", "Upcoming", "Football", "Spain", "LaLiga", "Bilbao vs Real Madrid",
             "CARDS OVER 4.5", "1.78", "", "", "b", ""]]


class PlanTest(unittest.TestCase):
    def test_new_row_next_id_received_and_blank_kickoff(self):
        new, dups, probs, checks = picks2.plan(
            [["International", "Euroleague", "Real Madrid vs Barça Basket", "OVER 160.5", "1.85"]],
            EXISTING, V, received="2026-12-08 10:15", batch="Tips 1")
        self.assertEqual((dups, probs, checks), ([], [], []))
        self.assertEqual(len(new), 1)
        r = new[0]
        self.assertEqual(r[0], "P-0008")
        self.assertAlmostEqual(r[1], picks2.serial("2026-12-08 10:15"))
        self.assertEqual(r[2:], ["", "", "Basketball", "International", "Euroleague",
                                 "Real Madrid vs Barça Basket", "OVER 160.5", 1.85, "", "", "Tips 1", ""])

    def test_duplicate_ignores_accents_case_and_spaces(self):
        new, dups, probs, _ = picks2.plan([["Spain", "LaLiga EA", "bilbao vs REAL MADRID", "CARDS  OVER 4.5", "1.8"]],
                                          EXISTING, V)
        self.assertEqual(new, [])
        self.assertEqual(dups[0][1], "P-0007")

    def test_same_market_twice_in_one_batch_logged_once(self):
        rows = [["Spain", "LaLiga", "Sevilla vs Getafe", "UNDER 2.5", "1.9"]] * 2
        new, dups, _, _ = picks2.plan(rows, EXISTING, V)
        self.assertEqual(len(new), 1)
        self.assertEqual(dups[0][1], "this batch")

    def test_ladder_one_row_per_line(self):
        new, _, probs, _ = picks2.plan([["Spain", "LaLiga", "Sevilla vs Getafe", "UNDER (2.5, 3*)", "2.05 / 1.7"]],
                                       EXISTING, V)
        self.assertEqual(probs, [])
        self.assertEqual([(r[8], r[9]) for r in new], [("UNDER 2.5", 2.05), ("UNDER 3*", 1.7)])

    def test_unknown_league_and_bad_odds_are_problems(self):
        _, _, probs, _ = picks2.plan([["Mars", "Red League", "A vs B", "OVER 2.5", "1.9"],
                                      ["Spain", "LaLiga", "C vs D", "OVER 2.5", "abc"]], EXISTING, V)
        self.assertEqual([n for n, _ in probs], [1, 2])

    def test_tennis_by_tour_and_kickoff_column(self):
        new, _, probs, _ = picks2.plan([["Challenger", "Soma Bay 2", "X vs Y", "ML HOME", "2.45", "2026-12-08 19:00",
                                         "2026-12-08 09:00"]], EXISTING, V, received="2026-12-08 08:00")
        self.assertEqual(probs, [])
        self.assertEqual(new[0][4], "Tennis")
        self.assertAlmostEqual(new[0][2], picks2.serial("2026-12-08 19:00"))
        self.assertAlmostEqual(new[0][1], picks2.serial("2026-12-08 09:00"))  # column 7 beats --received

    def test_near_spelling_event_is_a_check(self):
        _, _, _, checks = picks2.plan([["Spain", "LaLiga", "Bilbao vs Real Madrid CF", "CARDS OVER 5.5", "2.1"]],
                                      EXISTING, V)
        self.assertEqual(len(checks), 1)


if __name__ == "__main__":
    unittest.main()
