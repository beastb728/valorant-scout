"""List every VALORANT match for a team, with each map's score and result.

Uses only the small CSV files in the data repo (val/series.csv, meta/teams.csv,
meta/games.csv), so it runs in about a second and never opens a .zst feed.

Usage:
    python list_c9_matches.py                 # Cloud9 (VCT Americas)
    python list_c9_matches.py --team "Cloud9 GC"
    python list_c9_matches.py --team LOUD
"""

import argparse
import csv
import re
import sys
from collections import defaultdict

from config import DATA_DIR


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find_team_ids(team_name):
    """Return the VALORANT team IDs whose current or earlier name matches exactly.

    Names are matched exactly (case-insensitive) because "Cloud9" and "Cloud9 GC"
    are different teams. IDs are what we join on, since names can change.
    """
    wanted = team_name.strip().lower()
    rows = [r for r in read_csv(DATA_DIR / "meta" / "teams.csv") if r["title"] == "val"]

    def names(row):
        return [row["name"]] + [n for n in row["other_names"].split("; ") if n]

    ids = {r["team_id"] for r in rows if any(n.strip().lower() == wanted for n in names(r))}
    if not ids:
        # GRID sometimes adds a number, e.g. "LOUD (1)". Accept the name without it.
        ids = {r["team_id"] for r in rows
               if any(re.sub(r"\s*\(\d+\)$", "", n.strip()).lower() == wanted for n in names(r))}
    return ids


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--team", default="Cloud9", help='exact team name, e.g. "Cloud9 GC"')
    args = parser.parse_args()

    team_ids = find_team_ids(args.team)
    if not team_ids:
        sys.exit(f'No VALORANT team named "{args.team}" in meta/teams.csv')

    # Maps actually played, grouped by series. Skip invalid sessions.
    games_by_series = defaultdict(list)
    for g in read_csv(DATA_DIR / "meta" / "games.csv"):
        if g["title"] != "val" or g["session_valid"].lower() != "true":
            continue
        if g["team1_id"] in team_ids or g["team2_id"] in team_ids:
            games_by_series[g["series_id"]].append(g)

    series = [s for s in read_csv(DATA_DIR / "val" / "series.csv") if s["series_id"] in games_by_series]
    series.sort(key=lambda s: s["scheduled_start"])

    map_wins = map_losses = series_wins = series_losses = 0
    for s in series:
        games = sorted(games_by_series[s["series_id"]], key=lambda g: int(g["game_number"]))
        won = lost = 0
        lines = []
        for g in games:
            us, them = ("1", "2") if g["team1_id"] in team_ids else ("2", "1")
            score = f'{g[f"team{us}_score"]}-{g[f"team{them}_score"]}'
            if g["winner_team_id"] in team_ids:
                result, won = "W", won + 1
            elif g["winner_team_id"]:
                result, lost = "L", lost + 1
            else:
                result = "?"  # map has no recorded winner
            lines.append(f'    {result}  {g["map"]:<10} {score:>6}  vs {g[f"team{them}_name"]}')

        map_wins += won
        map_losses += lost
        if won > lost:
            series_wins += 1
        elif lost > won:
            series_losses += 1

        print(f'{s["scheduled_start"][:10]}  {s["event"]} ({s["stage"]})  series {s["series_id"]}')
        print(f'  {s["teams"]}  ->  maps {won}-{lost}')
        print("\n".join(lines))
        print()

    print(f"{args.team}: {len(series)} series ({series_wins}-{series_losses}), maps {map_wins}-{map_losses}")


if __name__ == "__main__":
    main()
