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


def row(rid, kick, sport, event, market, score="", result="", status=""):
    return [rid, "", kick, status, sport, "X", "L", event, market, "1.9", score, result, "b", ""]


class ResultForTest(unittest.TestCase):
    def test_lines_quarters_ml_btts(self):
        f = picks2.result_for
        self.assertEqual(f("OVER 2.5", "2-1"), "Won")
        self.assertEqual(f("UNDER 2.75", "2-1"), "Half lost")
        self.assertEqual(f("UNDER 3*", "2-1"), "Push")
        self.assertEqual(f("HOME -0.25", "1-1"), "Half lost")
        self.assertEqual(f("AWAY 0.0", "1-1"), "Push")
        self.assertEqual(f("ML HOME", "1-1"), "Lost")  # 1X2: draw loses
        self.assertEqual(f("BTTS YES", "1-0"), "Lost")

    def test_by_hand_markets_and_tennis(self):
        self.assertEqual(picks2.result_for("CARDS OVER 4.5", "1-1"), "")
        self.assertEqual(picks2.result_for("CORNERS HOME -1.5", "2-0"), "")
        self.assertEqual(picks2.result_for("OVER 22.5", "2-0", "Tennis"), "")
        self.assertEqual(picks2.result_for("ML AWAY", "0-2", "Tennis"), "Won")


class FillTest(unittest.TestCase):
    ROWS = [row("P-0001", "", "Football", "Sevilla vs Getafe", "UNDER 2.5"),
            row("P-0002", "", "Football", "Sevilla vs Getafe", "CARDS OVER 4.5"),
            row("P-0003", "2026-12-08 19:00", "Football", "Lazio vs Roma", "HOME 0.5"),
            row("P-0004", "2026-12-07 9:00", "Football", "Cup A vs Cup B", "OVER 2.5")]

    def test_kickoff_score_result_and_by_hand(self):
        w, lines = picks2.fill_plan(self.ROWS, {"sevilla vs getafe": ["07.12.2026 21:00", "FINISHED", "1-0"]})
        d = dict(w)
        self.assertAlmostEqual(d["C2"], picks2.serial("2026-12-07 21:00"))
        self.assertEqual((d["K2"], d["L2"], d["K3"]), ("1-0", "Won", "1-0"))
        self.assertNotIn("L3", d)
        self.assertIn("BY HAND", [t for t, _ in lines])

    def test_different_kickoff_is_check_not_written(self):
        w, lines = picks2.fill_plan(self.ROWS, {"Lazio vs Roma": ["2026-12-08 20:00", "", ""]})
        self.assertEqual(w, [])
        self.assertEqual(lines[0][0], "CHECK")
        w, _ = picks2.fill_plan(self.ROWS, {"Lazio vs Roma": ["2026-12-08 20:00", "", ""]}, overwrite=True)
        self.assertEqual([a for a, _ in w], ["C4"])

    def test_different_kickoff_gets_no_score_or_result(self):
        w, lines = picks2.fill_plan(self.ROWS, {"Lazio vs Roma": ["2026-12-18 19:00", "FINISHED", "2-0"]})
        self.assertEqual((w, [t for t, _ in lines]), ([], ["CHECK"]))

    def test_same_kickoff_unpadded_hour_is_no_change(self):
        w, lines = picks2.fill_plan(self.ROWS, {"Cup A vs Cup B": ["07.12.2026 09:00", "", ""]})
        self.assertEqual((w, lines), ([], []))

    def test_extra_time_or_postponed_is_ask(self):
        w, lines = picks2.fill_plan(self.ROWS, {"Cup A vs Cup B": ["07.12.2026 09:00", "AFTER EXTRA TIME", "3-2"]})
        self.assertEqual(w, [])
        self.assertEqual([t for t, _ in lines], ["ASK"])

    def test_unknown_lookup_event_is_missing(self):
        _, lines = picks2.fill_plan(self.ROWS, {"Nobody vs Noone": ["", "", ""]})
        self.assertEqual(lines[0][0], "MISSING")

    def test_todo_lists_unique_events(self):
        rows = self.ROWS + [row("P-0005", "2026-12-06 10:00", "Football", "Old vs Game", "OVER 2.5", "", "", "Needs result"),
                            row("P-0006", "2026-12-06 10:00", "Football", "Done vs Game", "OVER 2.5", "1-0", "Lost", "Settled")]
        ev = picks2.todo_events(rows)
        self.assertEqual([e for _, e, _, _ in ev], ["Old vs Game", "Sevilla vs Getafe"])


class KeySign(unittest.TestCase):
    def test_sign_of_the_line_matters(self):
        self.assertNotEqual(picks2.key("A vs B", "AWAY 0.5"), picks2.key("A vs B", "AWAY -0.5"))
        self.assertEqual(picks2.key("A vs B", "AWAY +0.5"), picks2.key("a vs b", "away 0.50"))
        self.assertEqual(picks2.key("A vs B", "AWAY \u22120.5"), picks2.key("A vs B", "AWAY -0.5"))
        self.assertEqual(picks2.key("A vs B", "HOME -0.0"), picks2.key("A vs B", "HOME 0"))
        self.assertEqual(picks2.key("A vs B", "UNDER 3*"), picks2.key("A vs B", "UNDER 3.0"))


if __name__ == "__main__":
    unittest.main()
