"""Find every kill a team made with a given weapon (Operator by default).

For each kill it records the map, round, killer and victim, both players'
positions, and whether it was the opening kill of the round. It prints a
summary per player and per map, and can save the kills to a CSV for the
heatmaps.

Usage:
    python operator_kills.py                        # Cloud9's Operator kills
    python operator_kills.py --team "Cloud9 GC"
    python operator_kills.py --weapon outlaw
    python operator_kills.py --series 2748746       # one match only
    python operator_kills.py --csv output/c9_op.csv

The CSV is derived from the licensed GRID data, so it goes in output/,
which .gitignore keeps out of git. Never commit it.
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict

import zstandard

from config import DATA_DIR
from list_c9_matches import find_team_ids, read_csv


def stream_events(path):
    """Yield (occurredAt, event) for every event in a .jsonl.zst feed, without decompressing to disk."""
    with zstandard.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            envelope = json.loads(line)
            for event in envelope["events"]:
                yield envelope["occurredAt"], event


def kill_weapon(event):
    """The weapon this kill was made with: the key that went up in the killer's round weaponKills."""
    weapons = event["actor"].get("stateDelta", {}).get("round", {}).get("weaponKills", {})
    return next(iter(weapons), None)


def round_info(event, killer_team_id, killer_id):
    """Return (game_id, round_number, is_opening_kill) from the event's seriesStateDelta."""
    game = event["seriesStateDelta"]["games"][0]
    segment = game["segments"][0]
    opening = False
    for team in segment.get("teams", []):
        if team["id"] == killer_team_id and team.get("firstKill"):
            opening = any(p["id"] == killer_id and p.get("firstKill") for p in team.get("players", []))
    return game["id"], segment.get("sequenceNumber"), opening


def kills_in_series(series_id, feed_path, team_ids, weapon, game_maps):
    kills = []
    for occurred_at, e in stream_events(feed_path):
        if e["type"] != "player-killed-player":
            continue
        killer, victim = e["actor"]["state"], e["target"]["state"]
        weapon_used = kill_weapon(e)
        if killer.get("teamId") not in team_ids or (weapon and weapon_used != weapon):
            continue
        game_id, round_no, opening = round_info(e, killer["teamId"], killer["id"])
        if game_id not in game_maps:
            continue  # abandoned/restarted map or invalid session: not a real game
        kpos = killer.get("game", {}).get("position", {})
        vpos = victim.get("game", {}).get("position", {})
        kills.append({
            "series_id": series_id,
            "game_id": game_id,
            "map": game_maps[game_id],
            "round": round_no,
            "weapon": weapon_used,
            "time": occurred_at,
            "killer": killer.get("name"),
            "killer_side": killer.get("side"),
            "killer_x": kpos.get("x"),
            "killer_y": kpos.get("y"),
            "victim": victim.get("name"),
            "victim_x": vpos.get("x"),
            "victim_y": vpos.get("y"),
            "opening_kill": opening,
        })
    return kills


def team_games(team_ids):
    """Valid maps a team played: {game_id: map name} and the set of their series IDs."""
    game_maps, team_series = {}, set()
    for g in read_csv(DATA_DIR / "meta" / "games.csv"):
        if g["title"] == "val" and g["session_valid"].lower() == "true" and team_ids & {g["team1_id"], g["team2_id"]}:
            game_maps[g["game_id"]] = g["map"]
            team_series.add(g["series_id"])
    return game_maps, team_series


def collect_kills(team_ids, weapon=None, series_id=None, progress=None):
    """Every kill by the team (with one weapon, or all weapons if weapon is None).

    Returns (kills, series_rows). progress(i, total, series_row) is called before
    each match file is read, so a CLI or dashboard can show progress.
    """
    game_maps, team_series = team_games(team_ids)
    if series_id:
        team_series &= {series_id}
    series_rows = [s for s in read_csv(DATA_DIR / "val" / "series.csv") if s["series_id"] in team_series]
    series_rows.sort(key=lambda s: s["scheduled_start"])

    kills = []
    for i, s in enumerate(series_rows, 1):
        if progress:
            progress(i, len(series_rows), s)
        kills += kills_in_series(s["series_id"], DATA_DIR / s["file"], team_ids, weapon, game_maps)
    return kills, series_rows


def _print_progress(i, total, s):
    print(f"[{i}/{total}] reading series {s['series_id']} ({s['teams']})", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--team", default="Cloud9", help='exact team name, e.g. "Cloud9 GC"')
    parser.add_argument("--weapon", default="operator", help="weapon name as GRID writes it, e.g. operator, outlaw, marshal")
    parser.add_argument("--series", help="only this series ID")
    parser.add_argument("--csv", help="also save every kill to this CSV (keep it in output/)")
    args = parser.parse_args()

    team_ids = find_team_ids(args.team)
    if not team_ids:
        sys.exit(f'No VALORANT team named "{args.team}" in meta/teams.csv')

    all_kills, series_rows = collect_kills(team_ids, args.weapon, args.series, progress=_print_progress)
    if args.series and not series_rows:
        sys.exit(f"{args.team} has no valid games in series {args.series}")

    print(f"\n{args.team}: {len(all_kills)} {args.weapon} kills in {len(series_rows)} series\n")
    if not all_kills:
        return

    by_player = defaultdict(lambda: {"kills": 0, "opening": 0})
    for k in all_kills:
        by_player[k["killer"]]["kills"] += 1
        by_player[k["killer"]]["opening"] += k["opening_kill"]
    print(f"{'Player':<15}{'Kills':>7}{'Opening':>9}")
    for name, st in sorted(by_player.items(), key=lambda kv: -kv[1]["kills"]):
        print(f"{name:<15}{st['kills']:>7}{st['opening']:>9}")

    print(f"\n{'Map':<12}{'Kills':>7}  Attack/Defense")
    by_map = Counter(k["map"] for k in all_kills)
    for m, n in by_map.most_common():
        sides = Counter(k["killer_side"] for k in all_kills if k["map"] == m)
        print(f"{m:<12}{n:>7}  {sides.get('attacker', 0)}/{sides.get('defender', 0)}")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(all_kills[0].keys()))
            writer.writeheader()
            writer.writerows(all_kills)
        print(f"\nSaved {len(all_kills)} kills to {args.csv}")


if __name__ == "__main__":
    main()
