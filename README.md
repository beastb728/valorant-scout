# VALORANT Scout

A scouting tool for VALORANT coaches, built for the Sky's The Limit 2026 Cloud9 x JetBrains Hackathon (Category 1: VALORANT Tactical Scouting, Operator Profiler).

It reads professional match data from GRID and answers questions a coach asks before a match: who holds the Operator, where they stand, on which side and map, and how often they take the opening duel.

## Status

Complete for submission. What's included:

- `list_c9_matches.py`: every map, score and result for a team.
- `operator_kills.py`: every kill a team made with the Operator (or any weapon), with map, round, side, both players' positions and whether it was the round's opening kill.
- `heatmap.py`: draws those kills on each map's minimap, with a density heatmap of where the killer stood, where the victim died, and opening kills highlighted.

- `app.py`: a Streamlit dashboard. Pick any team and weapon, filter by event and side, and see key findings, headline numbers, player and map tables, an interactive minimap with hover details, and a full kill log.
- `report.py`: a one-page PDF scouting report with plain-sentence findings (main player, side split, opening-kill rate, top maps and the most-used spot on each, named by map callout), player and map tables, and heatmaps of the top three maps. The dashboard has a download button for it.

## Write-ups

- `SUBMISSION.md`: project description, methodology and limitations.
- `DEMO_SCRIPT.md`: the demo video script.

## Setup

The match data is not in this repository. It is licensed for the hackathon only and must not be redistributed. Clone it next to this project:

```
hackathon/
├── stl-hackathon-2026-grid-starter/   # GRID data (not committed)
└── valorant-scout/                    # this repo
```

```bash
git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
cd stl-hackathon-2026-grid-starter && git sparse-checkout set val val-ability-supplements meta && cd ..

git clone https://github.com/beastb728/valorant-scout.git
cd valorant-scout
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

If the data lives somewhere else, set `STL_DATA_DIR` to its path.

## Usage

In PyCharm: open the folder, select the `.venv` interpreter if asked, then pick **Dashboard** or **Report Cloud9** from the run menu and press Run.

Dashboard from a terminal:

```bash
streamlit run app.py
```

The first time you open a team, its matches are read (about 1 to 2 seconds per match) and cached in `output/cache/`, so later loads are instant.

Command line:

```bash
python list_c9_matches.py --team "Cloud9"
python operator_kills.py --team "Cloud9" --csv output/c9_operator.csv
python operator_kills.py --team "Cloud9 GC" --weapon outlaw
python heatmap.py output/c9_operator.csv --player OXY
python report.py --team "Cloud9" --weapon operator
```

Map images, callout names and the coordinate transform come from [valorant-api.com](https://valorant-api.com). They are downloaded on first run into `.cache/`, which git ignores.

Files written to `output/` are derived from the licensed data and are ignored by git.

## Data

Match data provided by GRID. VALORANT is a trademark of Riot Games, Inc. This project is not endorsed by Riot Games.

## License

Code: MIT (see `LICENSE`). The GRID data is not covered by this license.
