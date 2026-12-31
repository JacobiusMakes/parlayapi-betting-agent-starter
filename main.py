"""Personal research model scaffold. Default execution is offline.

python main.py             local illustrative math only
python main.py --demo      one anonymous sample; environment keys ignored
python main.py --account   one account request after a hidden runtime key prompt

MIT covers code, not API data. Keep account results and executed notebooks private.
"""
from __future__ import annotations

import argparse
import getpass
import warnings
import json
import math
from collections import Counter
from typing import TYPE_CHECKING
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

if TYPE_CHECKING:
    from parlayapi_tools.core import Event

SPORT = "americanfootball_nfl"
SPORTS = ("americanfootball_nfl", "baseball_mlb", "basketball_nba", "icehockey_nhl",
          "mma_mixed_martial_arts", "soccer_epl")
MIN_BOOKS = 3  # existing analysis threshold

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def create_client(api_key):
    # Import only for an explicitly selected live mode; offline needs no install.
    from parlayapi_tools.core import ParlayAPIClient, ParlayAPIError

    class PrivateClient(ParlayAPIClient):
        def _request(self, path, params=None, *, needs_key):
            if needs_key and not self.api_key:
                raise ParlayAPIError("Enter your own key for account mode.")
            if not path.startswith("/") or path.startswith("//") or ".." in path or "\\" in path:
                raise ParlayAPIError("Use a fixed API path.")
            query = {key: value for key, value in (params or {}).items() if value is not None}
            url = "https://parlay-api.com" + path
            if query:
                url += "?" + urlencode(query)
            headers = {"Accept": "application/json"}
            if needs_key:
                headers["X-API-Key"] = self.api_key
            request = Request(url, headers=headers)
            try:
                with build_opener(NoRedirect()).open(request, timeout=30) as response:
                    body = response.read(10_000_001)
                    if response.status != 200 or len(body) > 10_000_000:
                        raise ParlayAPIError("Unexpected API response. No automatic retry.")
                    return json.loads(body)
            except HTTPError as error:
                error.close()
                failure = ParlayAPIError(f"API returned HTTP {error.code}. No automatic retry.")
                failure.status = error.code  # main() turns the status into plain words
                raise failure from None
            except (URLError, OSError, ValueError):
                raise ParlayAPIError("Request or JSON response failed. No automatic retry.") from None

    return PrivateClient(api_key=api_key, base_url="https://parlay-api.com")


def fetch_events(mode, sport, api_key=""):
    if mode not in {"offline", "demo", "account"} or sport not in SPORTS:
        raise ValueError("Choose a listed mode and supported sport.")
    if mode == "offline":
        return []
    if mode == "account" and (not api_key or any(ord(c) < 33 or ord(c) > 126 for c in api_key)):
        raise ValueError("Enter a valid key without whitespace or control characters.")
    client = create_client(api_key if mode == "account" else "")
    if mode == "account":
        return client.get_odds(sport, markets="h2h", odds_format="american")
    demo = client.demo_odds(sport)
    print("Demo: at most five US moneyline events; shared limit 60 requests/hour per IP.")
    print("Availability varies. Your account allowance applies only in explicit account mode.")
    return list(demo.events)


def american_to_prob(price: float) -> float:
    """Implied win probability of an American price, vig still included."""
    if price >= 100:
        return 100.0 / (price + 100.0)
    return -price / (-price + 100.0)


def prob_to_american(prob: float) -> int:
    """Fair American price for a probability."""
    if prob >= 0.5:
        return round(-100.0 * prob / (1.0 - prob))
    return round(100.0 * (1.0 - prob) / prob)


def comparable_books(sides, boards):
    """Keep one complete, valid moneyline per distinct bookmaker key."""
    if len(sides) != len(set(sides)) or any(not isinstance(s, str) or not s.strip() for s in sides):
        return {}
    boards = list(boards)
    key_counts = Counter(key.strip().casefold() for key, _ in boards if isinstance(key, str))
    accepted = {}
    for key, outcomes in boards:
        if not isinstance(key, str) or not key.strip() or key_counts[key.strip().casefold()] != 1:
            continue
        if len(outcomes) != len(sides):
            continue
        prices = dict(outcomes)
        if set(prices) != set(sides):
            continue
        if any(type(p) not in (int, float) or not math.isfinite(p) or abs(p) < 100
               for p in prices.values()):
            continue
        accepted[key] = prices
    return accepted


def event_book_prices(event: Event):
    if event.sport_key not in SPORTS:
        return {}
    sides = [event.home_team, event.away_team]
    if event.sport_key.startswith("soccer_"):
        sides.append("Draw")
    boards = []
    for book in event.bookmakers:
        moneylines = [m for m in book.markets if m.key == "h2h"]
        outcomes = ([(o.name, o.price) for o in moneylines[0].outcomes]
                    if len(moneylines) == 1 else [])
        boards.append((book.key, outcomes))
    return comparable_books(sides, boards)


def average_probabilities(books):
    """Normalize inside each eligible book, then give each book equal weight."""
    if len(books) < MIN_BOOKS:
        return {}
    totals = {}
    for prices in books.values():
        implied = {side: american_to_prob(price) for side, price in prices.items()}
        total = sum(implied.values())
        for side, probability in implied.items():
            totals[side] = totals.get(side, 0.0) + probability / total
    return {side: total / len(books) for side, total in totals.items()}


def no_vig_consensus(event: Event) -> dict[str, float]:
    """Consensus for the named outcomes on at least three complete books."""
    return average_probabilities(event_book_prices(event))


def best_quote(books, side):
    key = max(books, key=lambda book: books[book][side])
    return key, books[key][side]


def run_offline_example(include_draw=False):
    """Compare a fictional soccer match without importing the client."""
    sides = ("Northport", "Harbor City", "Draw")
    boards = [
        ("Atlas", list(zip(sides, (-110, 280, 250)))),
        ("Birch", list(zip(sides, (100, 260, 250)))),
        ("Cedar", list(zip(sides, (105, 240, 235)))),
        ("Delta", [("Northport", 500), ("Harbor City", -150)]),
    ]
    if include_draw:
        boards[-1][1].append(("Draw", 330))
    books = comparable_books(sides, boards)
    fair = average_probabilities(books)
    print("Fictional soccer match: Northport vs Harbor City")
    print(f"{len(books)} of {len(boards)} books have both teams and Draw: " + ", ".join(books))
    if not fair:
        print(f"At least {MIN_BOOKS} complete books are needed for this comparison.")
        return
    print("Outcome       Consensus   Best complete-book price")
    for side in sides:
        key, price = best_quote(books, side)
        print(f"{side:<13} {fair[side]:>7.2%}   {price:+.0f} ({key})")


# ---------------------------------------------------------------------------
# >>> YOUR MODEL GOES HERE <<<
#
# This is the extension point, and the only function meant to be replaced.
# It receives one event plus the market's no-vig consensus and returns your
# probability per side. The starter's default just hands the consensus
# back, so any edge you see below comes purely from line shopping (a best
# price that beats the de-vigged market average).
#
# Ideas: an Elo or power rating, a Poisson goals model, injury news, or an
# LLM agent built on these same tools (see the README's agent-tools link).
# ---------------------------------------------------------------------------
def your_model(event: Event, market_fair: dict[str, float]) -> dict[str, float]:
    return market_fair


def failure_message(mode, status):
    """Plain words for a failed request. Never includes the key or the server's text."""
    if status == 429 and mode == "demo":
        reason = ("The keyless demo allows 60 requests an hour per IP address and this address has "
                  "used them (HTTP 429). Try again within an hour, or use --account with a free key.")
    elif status == 429:
        reason = "Too many requests in a short time (HTTP 429). Wait, then run it again."
    elif status == 401:
        reason = ("The key was not accepted (HTTP 401). Copy it again from "
                  "https://parlay-api.com/dashboard.")
    elif status == 403 and mode == "account":
        reason = ("Refused (HTTP 403). Check access and remaining credits at "
                  "https://parlay-api.com/dashboard before retrying. If your credits are used up, wait for "
                  "the reset or review plans at https://parlay-api.com/pricing first.")
    elif status == 402:
        reason = "The account has a billing problem (HTTP 402). See https://parlay-api.com/dashboard."
    elif status:
        reason = f"The API returned HTTP {status}."
    else:
        reason = "No readable answer from parlay-api.com. Check your network."
    return reason + " No automatic retry. Offline mode still works."


def key_problem(key):
    """Why a typed key cannot be sent, or "" if it can. Never repeats the key."""
    if not key:
        return "No key was entered."
    if any(ord(c) < 33 or ord(c) > 126 for c in key):
        return ("The key has a space, a control character or a non-ASCII character in it. "
                "Copy it again from https://parlay-api.com/dashboard.")
    return ""


def empty_message(sport, events):
    """Say why there is no table: no games at all, or too few complete books."""
    if not events:
        return (f"No {sport} games are listed right now; the sport may be between seasons. "
                "Try another sport (--sport here, SPORT in the notebook).")
    return (f"{len(events)} {sport} game(s) returned, but none has a complete moneyline at "
            f"{MIN_BOOKS} or more books yet. Try later or another --sport.")


def build_rows(events: list[Event]) -> list[tuple[str, str, str, str, str, float]]:
    rows = []
    for event in events:
        books = event_book_prices(event)
        fair = average_probabilities(books)
        model = your_model(event, fair)
        for side in sorted(fair, key=fair.get, reverse=True):
            if side not in model:
                continue
            book, price = best_quote(books, side)
            edge = (model[side] - american_to_prob(price)) * 100.0
            rows.append((event.matchup, side, f"{prob_to_american(fair[side]):+d}",
                         f"{price:+.0f} ({book})", f"{model[side]:.1%}", edge))
    return rows


def print_table(rows: list[tuple[str, str, str, str, str, float]]) -> None:
    header = ("MATCHUP", "SIDE", "FAIR", "BEST COMPLETE-BOOK PRICE", "MODEL P", "EDGE")
    widths = [max(len(str(r[i])) for r in rows + [header]) for i in range(5)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths) + "  {:>6}"
    print(fmt.format(*header))
    print(fmt.format(*("-" * w for w in widths), "-" * 6))
    for row in rows:
        print(fmt.format(*row[:5], f"{row[5]:+.1f}pp"))

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--include-draw", action="store_true",
                      help="add the missing draw price to the fictional offline match")
    mode.add_argument("--demo", action="store_true", help="one anonymous API sample")
    mode.add_argument("--account", action="store_true", help="one private request; prompts for your key")
    parser.add_argument("--sport", choices=SPORTS, default=SPORT)
    args = parser.parse_args(argv)
    chosen_mode = "account" if args.account else "demo" if args.demo else "offline"
    print("parlayapi-betting-agent-starter | mode=" + chosen_mode)
    if chosen_mode == "offline":
        run_offline_example(include_draw=args.include_draw)
        print("Choose --demo for one anonymous sample or --account for your own private request.")
        return 0
    key = ""
    try:
        # Fail on a missing library before asking for a key.
        from parlayapi_tools.core import ParlayAPIClient  # noqa: F401
        if chosen_mode == "account":
            # The standard library can fall back to visible input. Stop before that read.
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    key = getpass.getpass("Your own ParlayAPI key (hidden; account credits apply): ").strip()
            except getpass.GetPassWarning:
                print("Hidden input is unavailable. Use a private terminal with hidden input "
                      "or run --demo without a key. No request was sent.", file=sys.stderr)
                return 1
            except KeyboardInterrupt:
                print("Cancelled. No request was sent.", file=sys.stderr)
                return 1
            problem = key_problem(key)
            if problem:
                print(problem + " No request was sent. Offline mode still works.", file=sys.stderr)
                return 1
        events = fetch_events(chosen_mode, args.sport, key)
    except ImportError:
        print("Live modes need one library: python -m pip install -r requirements.txt "
              "(Python 3.10 or newer, and git).", file=sys.stderr)
        return 1
    except (EOFError, NotImplementedError):  # the key prompt had nothing to read from
        print("No key could be read because there is no interactive prompt here. Run this in a "
              "terminal or an interactive notebook. No request was sent. Offline mode still works.",
              file=sys.stderr)
        return 1
    except (RuntimeError, ValueError, OSError) as error:
        print(failure_message(chosen_mode, getattr(error, "status", None)), file=sys.stderr)
        return 1
    finally:
        key = ""
    rows = build_rows(events)
    if not rows:
        print(empty_message(args.sport, events))
        return 0
    print_table(rows)
    left_out = sum(not no_vig_consensus(event) for event in events)
    if left_out:
        print(f"{left_out} of {len(events)} games are not shown: no complete moneyline at "
              f"{MIN_BOOKS} or more books yet.")
    print("Keep these runtime results private. Clear notebook outputs before sharing code.")
    print("FAIR and EDGE use the existing model assumptions; they are not profit forecasts.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
