# Kansai keyword research

Internal tool for Kansai Group: finds which Google searches Malaysians use for recond and used cars, in English, Bahasa Melayu and 中文, and which states search each one most. Kept separate from the public website (kansaigroupweb).

## What's here

| Path | What it is |
| --- | --- |
| `collector/trends-collector.js` | Pulls Google Trends data (Malaysia, web search) from a browser tab on trends.google.com |
| `scripts/build.py` | Turns a pull into `keywords.csv` + `keyword_states.csv` and compares it with the previous run |
| `data/keyword_meta.csv` | Language and intent for each keyword. Add new keywords here |
| `data/YYYY-MM-DD/` | One folder per run: `raw.tsv` (the pull), `keywords.csv`, `keyword_states.csv` |
| `dashboard/index.html` | **Open this.** The keyword tool: overview, by state, keyword list, compare runs, post keywords. All runs built in: double-click to open in any browser, works on phones |
| `dashboard/template.html` | Template for it; `scripts/make_dashboard.py` builds in every run from `data/` |
| `dashboard/claude-artifact-page.html` | Page of the claude.ai version of the dashboard (only works inside Claude) |

## How the numbers work

- Source: Google Trends, Malaysia, web search. Trends gives relative interest, not search counts.
- **interest_vs_used_car**: every batch of 4 keywords is pulled together with "used car", so all keywords are on one scale where "used car" = 100 (past 12 months).
- **change_30d**: the last 30 days against the 30 days before. Keywords under 10 are marked "too few searches" because their daily numbers are mostly zero.
- **keyword_states.csv**: for each keyword, 100 = the state where it is the biggest share of searches. Small states can top a list on few searches. For small keywords the leading state changes between pulls (Google samples), so only act on leads that hold for a month.
- Not available from Trends: real search counts (Google Ads Keyword Planner), the queries that reach kansaigroup.my (Search Console), and Google Maps search terms (Business Profile, never split by state).

## Refreshing (monthly)

Ask Claude in the Kansai project: "refresh the keywords and compare with last month" (skill `kansai-keyword-research`). By hand:

1. Open `https://trends.google.com/trends/explore?geo=MY&hl=en` in a browser that Claude's browser tool controls, as `tab`.
2. Paste `collector/trends-collector.js`, then run `let S = await runBatches(SEEDS)` (run again if it says time limit). Add new models to `SEEDS` and to `data/keyword_meta.csv`.
3. Save the output as `data/<today>/raw.tsv` (keyword, interest, 30-day change, states, rising searches; tab separated).
4. Run `python3 scripts/build.py data/<today> data/<last run>`. It writes the CSVs and prints what moved.
5. Run `python3 scripts/make_dashboard.py` to rebuild `dashboard/index.html`, then commit the new folder.

Google limits requests: if a batch returns 429, wait a minute and rerun only that batch.
