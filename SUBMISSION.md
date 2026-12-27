# valorant-scout: submission write-up

Sky's The Limit 2026 (Cloud9 x JetBrains), Category 1: VALORANT Tactical Scouting, Operator Profiler.

## Short description

valorant-scout turns raw GRID match feeds into a scouting report on any team's sniper.
Pick a team and a weapon, and it tells you who holds the Operator, on which maps and
side, where they stand, and how often they win the first duel of the round. You get
an interactive dashboard and a one-page PDF to send to the team before a match.

Example, Cloud9 (19 series in the dataset): 55 Operator kills, 49 of them by OXY (89%).
All 55 came on defense. 16 were the round's opening kill. They cluster on Pearl
around B Screen and on Haven around B Site. A team preparing for Cloud9 now knows
which half to expect the Operator and which angles to clear first.

## What it does

| Part | What you get |
|---|---|
| Dashboard (`app.py`) | Any team, any weapon, filters for event and side. Headline numbers, written key findings, player and map tables, an interactive minimap (hover shows round, victim and callout), and a full kill log. |
| PDF report (`report.py`) | One A4 page: headline numbers, findings in plain sentences, player and map tables, heatmaps of the three most-played maps. One click from the dashboard, or from the command line. |
| Heatmaps (`heatmap.py`) | Kill positions on the official minimap: density of where the shooter stood, a line to each victim, opening kills marked with stars. |
| Data tools (`operator_kills.py`, `list_c9_matches.py`) | Export every kill with a given weapon to CSV; list a team's maps, scores and results. |

## Methodology

**1. Data.** GRID's VALORANT event feeds from the hackathon starter repo: one
zstd-compressed JSON Lines file per series (857 series), about four thousand events
each, plus the metadata CSVs (series, teams, games, rosters). Games that the metadata
marks as invalid sessions are skipped.

**2. Finding the kills.** Each file is streamed line by line, never loaded whole, so it
runs on an ordinary laptop. For every `player-killed-player` event the tool reads:
- the weapon, from the key added to the killer's `weaponKills` in that event;
- the killer's and victim's positions at the moment of the kill;
- the game and round number, and which side the killer's team was on;
- whether it was the round's opening kill, from GRID's `firstKill` flags.

Only kills by players on the chosen team are kept. A team's whole history takes
about 25 seconds the first time and is cached after that.

**3. Positions to the map.** GRID positions are game coordinates in centimetres. Each
map's official transform from valorant-api.com (multipliers and offsets, with x and y
swapped) converts them to minimap pixels. Each point is also matched to the nearest
named callout from the same source, which is how a cluster becomes "B Screen"
instead of a coordinate.

**4. Findings.** The written findings come from simple, explainable rules:
- **Main player:** the player with the most kills, and their share.
- **Side split:** attack vs defense kills. When one side is 0, the report says so.
- **Opening kills:** share of kills that were the round's first.
- **Top maps:** maps with the most kills.
- **Hot spot per map:** for each kill, count the kills whose shooter stood within 6 m.
  The kill with the most neighbours marks the spot, named by its nearest callout. A
  spot is reported only if at least 3 kills support it, so two kills never become a
  "pattern".

**5. Heatmaps.** Each shooter position adds a Gaussian bump (width 2.5% of the image)
to a density grid, which is masked to stay transparent where there are no kills.

**6. Checks.** Results were checked against the data rather than trusted:
- Side labels flip at halftime as expected.
- "OXY has 0 Operator kills on attack" was checked: OXY has 401 attack kills with
  other weapons, so the side data is present and the finding is real.
- Plotted positions land on walkable parts of the map (checked on Pearl and Haven).
- Dashboard numbers match the command-line output.

## Limitations

- **Kills, not buys.** The tool sees Operator kills, not Operator purchases. A player
  who buys the Operator and gets no kills doesn't show up, and "0 kills on attack" can
  mean they rarely buy it on attack or that it never worked there.
- **Shooter position at the kill.** The hot spot is where the shooter was when they got
  the kill, not where they set up at the start of the round.
- **Dataset coverage.** Only the events and series in the GRID sample are used. Small
  teams or rare weapons can have too few kills for a hot spot; the report says nothing
  rather than guess.
- **Callouts** are the nearest named region, so a spot on the border of two regions
  can take either name.

## Built with

Python 3.10, pandas, numpy, zstandard, matplotlib, Plotly, Streamlit.
PyCharm: project, interpreter and shared run configurations (`.idea/`, `.run/`), so
the dashboard and report run with one click after opening the repo.
Map images, callouts and coordinate transforms from valorant-api.com.

## Legal

Match data provided by GRID for this hackathon; it is not included in the repository.
valorant-scout was created under Riot Games' "Legal Jibber Jabber" policy using assets
owned by Riot Games. Riot Games does not endorse or sponsor this project.
Code: MIT license.
