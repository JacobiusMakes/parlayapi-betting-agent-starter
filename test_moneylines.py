"""Regression cases for comparable moneyline outcomes, with fictional data."""
import contextlib
import io
import json
import math
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import main


SIDES = ("Northport", "Harbor City", "Draw")


def book(key, *prices):
    outcomes = [SimpleNamespace(name=side, price=price) for side, price in zip(SIDES, prices)]
    return SimpleNamespace(key=key, markets=[SimpleNamespace(key="h2h", outcomes=outcomes)])


def fixture(*books, sport="soccer_epl"):
    return SimpleNamespace(sport_key=sport, home_team=SIDES[0], away_team=SIDES[1],
                           matchup="Harbor City at Northport", bookmakers=books)


class ComparableMoneylineTests(unittest.TestCase):
    def test_three_way_average_and_best_price_share_the_complete_books(self):
        even = [book(key, 200, 200, 200) for key in ("A", "B", "C")]
        event = fixture(*even, book("partial", 500, -150))
        fair = main.no_vig_consensus(event)
        self.assertEqual(set(fair), set(SIDES))
        for side in SIDES:
            self.assertAlmostEqual(fair[side], 1 / 3)
        rows = main.build_rows([event])
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row[3] == "+200 (A)" for row in rows))

    def test_draw_and_repeated_book_cannot_fill_three_book_minimum(self):
        samples = [
            book("C", 150, -110), book("", 200, 200, 200),
            book("C", 150, 200, 99), book("C", 150, 200, float("nan")),
            book("C", 150, 200, math.inf), book("C", 150, 200, None),
            book("C", 150, 200, True), book("a", 150, 200, 300),
        ]
        repeated_side = book("C", 200, 200, 200)
        repeated_side.markets[0].outcomes[-1].name = SIDES[0]
        duplicate_market = book("C", 200, 200, 200)
        duplicate_market.markets *= 2
        for third in samples + [repeated_side, duplicate_market]:
            with self.subTest(third=third):
                event = fixture(book("A", 200, 200, 200), book("B", 200, 200, 200), third)
                self.assertEqual(main.no_vig_consensus(event), {})
                self.assertEqual(main.build_rows([event]), [])

    def test_two_way_sport_uses_two_identified_sides(self):
        event = fixture(*(book(key, -110, -110) for key in ("A", "B", "C")),
                        book("other-shape", 400, 200, 200), sport="basketball_nba")
        self.assertEqual(main.no_vig_consensus(event), {SIDES[0]: 0.5, SIDES[1]: 0.5})
        self.assertEqual(len(main.build_rows([event])), 2)
        event.sport_key = ""
        self.assertEqual(main.build_rows([event]), [])

    def test_empty_board_and_thin_board_get_different_words(self):
        self.assertIn("between seasons", main.empty_message("baseball_mlb", []))
        self.assertIn("2 basketball_nba game(s)", main.empty_message("basketball_nba", [1, 2]))

    def test_table_says_how_many_games_were_left_out(self):
        full = fixture(*(book(key, 200, 200, 200) for key in ("A", "B", "C")))
        thin = fixture(book("A", 200, 200, 200))
        output = io.StringIO()
        with patch.dict("sys.modules", {"parlayapi_tools": SimpleNamespace(),
                                        "parlayapi_tools.core": SimpleNamespace(ParlayAPIClient=None)}), \
             patch.object(main, "fetch_events", return_value=[full, thin]), \
             contextlib.redirect_stdout(output):
            self.assertEqual(main.main(["--demo"]), 0)
        self.assertIn("1 of 2 games are not shown", output.getvalue())

    def test_second_scenario_accepts_delta(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main.main(["--include-draw"]), 0)
        for part in ("4 of 4 books", "39.42%", "+500 (Delta)", "+330 (Delta)"):
            self.assertIn(part, output.getvalue())

    def test_browser_kernel_rejects_live_modes_before_install_or_request(self):
        notebook = json.loads(Path(__file__).with_name("starter.ipynb").read_text())
        for mode in ("account", "demo"):
            ns = {"MODE": mode}
            install_cell = "".join(notebook["cells"][2]["source"])
            with patch("sys.platform", "emscripten"), patch("subprocess.run") as install:
                with self.assertRaisesRegex(ValueError, "offline mode"):
                    exec(install_cell, ns)
                install.assert_not_called()
                with self.assertRaisesRegex(ValueError, "offline mode"):
                    exec("".join(notebook["cells"][9]["source"]), ns)

    def test_notebook_and_cli_exercise_agree(self):
        ns = {}
        notebook = json.loads(Path(__file__).with_name("starter.ipynb").read_text())
        notebook_stdout = io.StringIO()
        with contextlib.redirect_stdout(notebook_stdout):
            import __future__
            for cell in notebook["cells"]:
                if cell["cell_type"] == "code":
                    exec(compile("".join(cell["source"]), "<notebook>", "exec",
                                 flags=__future__.annotations.compiler_flag), ns)
        cli_stdout = io.StringIO()
        with contextlib.redirect_stdout(cli_stdout):
            self.assertEqual(main.main([]), 0)
        self.assertEqual(notebook_stdout.getvalue(), cli_stdout.getvalue())
        self.assertIn("3 of 4 books", cli_stdout.getvalue())
        self.assertIn("47.00%", cli_stdout.getvalue())
        self.assertIn("+105 (Cedar)", cli_stdout.getvalue())
        self.assertNotIn("+500", cli_stdout.getvalue())
