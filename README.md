# parlayapi-betting-agent-starter

**ParlayAPI account:** Free 1,000 credits a month, no card. Starter is $5 a month for 20,000 credits ([all plans](https://parlay-api.com/pricing)).

**First commands**, no key and nothing to install (fictional match, Python 3.9 or newer):

```sh
git clone https://github.com/JacobiusMakes/parlayapi-betting-agent-starter
cd parlayapi-betting-agent-starter
python3 main.py
```

On Windows, type `py` where a command says `python3`.

Compare fictional soccer moneylines from four bookmakers using Python or Colab. Three quote Northport, Harbor City and Draw. Delta offers Northport at +500 but has no draw price. Run the example to see which books can be compared and what price remains.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/JacobiusMakes/parlayapi-betting-agent-starter/blob/main/starter.ipynb)
[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/JacobiusMakes/parlayapi-betting-agent-starter?quickstart=1)

## Four books, three complete markets

[Run the match in your browser](https://jupyter.org/try-jupyter/lab/index.html?fromURL=https%3A%2F%2Fraw.githubusercontent.com%2FJacobiusMakes%2Fparlayapi-betting-agent-starter%2Fmain%2Fstarter.ipynb). Choose **Python (Pyodide)** if prompted. Wait for its status to show **Idle**, then choose **Run → Run All Cells**. JupyterLite loads the Python runtime in your browser. The fictional exercise runs without a sports API request or an account. You can also run `python3 main.py` locally or use Colab. The default exercise uses only Python. It normalizes the implied probabilities inside each complete book, then averages the three books with equal weight.

| Outcome | Consensus probability | Highest price among the three complete books |
| --- | ---: | --- |
| Northport | 47.00% | +105 (Cedar) |
| Harbor City | 25.96% | +280 (Atlas) |
| Draw | 27.04% | +250 (Atlas, tied with Birch) |

For the second scenario, set `INCLUDE_FICTIONAL_DRAW = True` in the first notebook code cell and run all cells again. Locally, run `python3 main.py --include-draw`. Delta now quotes Draw at +330. All four books qualify, Northport’s consensus changes to 39.42%, and its highest eligible price becomes +500.

The soccer example requires both named teams and Draw. The other supported sports use two named participants. A book contributes once when its key, market and outcome prices are unambiguous. At least three distinct, complete books must qualify. Matching names and sides is a first check. For a real event, also confirm the period, settlement rules and market times.

## First run

**Colab:** open the notebook and run all cells. The default `offline` mode runs
the four-book exercise without installing packages, accessing the network, or
prompting for a key. Set `MODE` to `demo` only when you want the cloud runtime to
install the dependency and make one anonymous sample request. Google account and
runtime availability requirements still apply.

**Codespaces:** open the existing project. Creation installs the dependency;
attaching or reopening the editor does not run an API request. In the terminal:

```bash
python main.py
python main.py --demo
```

The first command is offline. The second makes one anonymous sample request and
ignores environment keys. Codespaces uses the reader's GitHub account and runtime
allowance. Creating a codespace is not a directory listing or a publication step.

**Local live modes:** they need one library, which requires Python 3.10 or newer
and git. From the cloned folder, install it into a virtual environment:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py --demo --sport basketball_nba
```

The demo is at most five US moneyline events with a shared limit of 60 requests
per hour per IP. Availability varies by sport, event and source. Supported sports
are NFL, MLB, NBA, NHL, EPL and MMA; `python main.py --help` lists the exact keys.
A sport between seasons (MLB in winter, for example) returns no games, and the
program says so. A request that is refused names the reason, such as the demo's
hourly limit (HTTP 429).

## Your own account, explicit private use

To evaluate your own sport and market, [create a ParlayAPI account](https://parlay-api.com/signup?utm_source=github&utm_medium=python_starter&utm_campaign=complete_moneylines), check your plan’s coverage, then choose:

```bash
python main.py --account --sport basketball_nba
```

One run is one request for US moneylines, which costs 1 credit. Use a private terminal for the hidden key prompt. Never paste it into source, a command
argument, a notebook cell, or a shared file. The request uses your account allowance.
The program does not read keys from the environment to decide its mode. The default run stays offline.

In Colab, first use a private notebook copy, set `MODE = "account"`, and run it.
The same hidden prompt and explicit account request apply. Clear outputs before
sharing code, and restart the runtime when finished. No key is persisted by the
starter. Other notebook hosts can save outputs differently; the configured Colab
output-omission flag is an extra precaution, not a privacy guarantee.

Requests use the fixed `https://parlay-api.com` origin, put the key only in a header,
reject redirects, bound response size and time, and do not retry automatically.
Errors do not print response bodies or remote error text.

If Python warns that it cannot hide your typing, the starter stops before reading your key. Switch to a private terminal that supports hidden entry, or use `--demo`. Never send a key to a coding assistant.

### What if I follow the NBA and NFL?

Try one anonymous sample per league first. Availability changes with the season.

```sh
python main.py --demo --sport basketball_nba
python main.py --demo --sport americanfootball_nfl
```

The starter makes one account request per run. A refresh of both leagues takes two runs. For personal research, budget one credit per league for US moneylines. Suppose you check for three hours on 20 days in one billing month.

- NBA every five minutes uses 36 checks × 20 days = **720 credits**. That fits Free.
- NBA and NFL every five minutes use **1,440 credits**. One league every minute uses **3,600 credits**. Both schedules fit [Starter at US$5 a month for 20,000 credits](https://parlay-api.com/signup?tier=starter&billing_interval=month&utm_source=github&utm_medium=python_starter&utm_campaign=complete_moneylines&utm_content=terminal_two_sports).

These are separate examples with no other calls. End each session before the next check at the three-hour mark. Checking more often can return the same prices. The starter does no polling. Already have a key? [Check your remaining credits](https://parlay-api.com/dashboard) before changing plans.

**Pour le Canada francophone** — Pour suivre la NBA et la NFL toutes les cinq minutes, trois heures par jour pendant vingt jours, prévoyez 1 440 crédits. Ce calcul porte sur les cotes du marché américain. Vérifiez les sources offertes pour chaque match avant de choisir un forfait.

## The existing model extension

```python
def your_model(event: Event, market_fair: dict[str, float]) -> dict[str, float]:
    return market_fair
```

The default returns the same consensus probabilities. `FAIR` is that calculated
baseline; `EDGE` compares the selected model probability with the chosen price's
implied probability. The difference is displayed in percentage points (pp). The price and baseline both use the same eligible books. These estimates depend on the available quotes and your chosen model.
The dependency and optional Colab install are pinned to the same reviewed public
commit (`8d0630fc1113434ba61ec14695ed42ed96c4396e`). The typed event models come from
[parlayapi-agent-tools](https://github.com/JacobiusMakes/parlayapi-agent-tools).

## Sharing and license

Share the code, not keys, saved API outputs, account notebooks, or data files.
Each person supplies their own account for personal or internal research. MIT
licenses software; it does not license API data for public redisplay or
redistribution. The [applicable terms](https://parlay-api.com/terms) and written
agreements govern data. These tool defaults do not change existing contracts.

Current [API docs](https://parlay-api.com/docs), [plans](https://parlay-api.com/pricing),
[Python SDK](https://github.com/JacobiusMakes/parlay-api-python), and
[worked notebooks](https://github.com/JacobiusMakes/parlayapi-notebooks).

## Offline verification

```bash
python3 -m unittest discover -v
```

Tests run the default program and notebook with network and prompts blocked.
Explicit demo/account tests use mocked transport and fake keys. No real API
request or native Colab/Codespaces execution is claimed by these local tests.
