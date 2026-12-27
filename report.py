"""One-page scouting report (PDF) on a team's use of a weapon.

The report states the findings in plain sentences (who uses the weapon, on
which side and maps, how often they take the opening duel, and the spot they
use most on each map), with player stats and minimap heatmaps of the top maps.

Usage:
    python report.py                                  # Cloud9, Operator
    python report.py --team "Cloud9 GC" --weapon outlaw
    python report.py --team LOUD --out output/reports/loud.pdf

Reports are built from the licensed GRID data, so they go in output/reports/,
which git ignores. Share them with judges, not in the repo.
"""

import argparse
import io
import math
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import DATA_DIR
from heatmap import draw_on_ax
from list_c9_matches import find_team_ids, read_csv
from minimap import callout_name
from operator_kills import collect_kills

ROOT = pathlib.Path(__file__).resolve().parent
CACHE_DIR = ROOT / "output" / "cache"
SPOT_RADIUS = 600  # game units (cm): kills within 6 m of each other count as one spot


# ---------- data ----------

def get_team_kills(team_id, progress=None):
    """All kills by a team (every weapon), cached per team in output/cache/."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"kills_{team_id}.csv"
    if cache.exists():
        return pd.read_csv(cache)
    kills, _ = collect_kills({team_id}, weapon=None, progress=progress)
    df = pd.DataFrame(kills)
    df.to_csv(cache, index=False)
    return df


def add_events(df):
    events = {r["series_id"]: r["event"] for r in read_csv(DATA_DIR / "val" / "series.csv")}
    df = df.copy()
    df["event"] = df["series_id"].astype(str).map(events)
    return df


# ---------- analysis ----------

def hot_spot(map_kills):
    """The spot a weapon is used from most on one map.

    For each kill, count the kills whose killer stood within SPOT_RADIUS. The
    kill with the most neighbours marks the spot; returns (callout, count) or None.
    """
    pts = map_kills[["killer_x", "killer_y"]].dropna().to_numpy(dtype=float)
    if len(pts) < 2:
        return None
    best_i, best_n = 0, 0
    for i, (x, y) in enumerate(pts):
        n = sum(math.hypot(x - a, y - b) <= SPOT_RADIUS for a, b in pts)
        if n > best_n:
            best_i, best_n = i, n
    if best_n < 3:  # two kills near each other is not a pattern
        return None
    x, y = pts[best_i]
    near = [(a, b) for a, b in pts if math.hypot(x - a, y - b) <= SPOT_RADIUS]
    cx = sum(a for a, _ in near) / len(near)
    cy = sum(b for _, b in near) / len(near)
    try:
        name = callout_name(map_kills["map"].iloc[0], cx, cy)
    except KeyError:
        name = None
    return name, best_n


def findings(kills, team, weapon, team_total_kills):
    """Plain-sentence findings for a coach. kills = this weapon's kills only."""
    out = []
    n = len(kills)
    opening = kills["opening_kill"].astype(str).eq("True")
    players = kills["killer"].value_counts()
    main, main_n = players.index[0], int(players.iloc[0])

    share = main_n / n
    if share >= 0.7:
        out.append(f"{main} is the {weapon.title()} player: {main_n} of {n} kills ({share:.0%}).")
    else:
        others = ", ".join(f"{p} ({c})" for p, c in players.iloc[1:3].items())
        out.append(f"{weapon.title()} kills are shared: {main} {main_n} of {n}, then {others}.")

    attack = int((kills["killer_side"] == "attacker").sum())
    defense = int((kills["killer_side"] == "defender").sum())
    if attack == 0:
        out.append(f"Every {weapon.title()} kill came on defense ({defense} of {n}). Expect rifles on attack.")
    elif defense == 0:
        out.append(f"Every {weapon.title()} kill came on attack ({attack} of {n}).")
    else:
        lean = "defense" if defense >= attack else "attack"
        out.append(f"Side split: {defense} on defense, {attack} on attack (leans {lean}).")

    out.append(f"{int(opening.sum())} of {n} kills ({opening.mean():.0%}) were the first kill of the round.")

    by_map = kills["map"].value_counts()
    top_maps = ", ".join(f"{m.title()} ({c})" for m, c in by_map.iloc[:3].items())
    out.append(f"Most used on {top_maps}.")

    for m in by_map.index[:3]:
        spot = hot_spot(kills[kills["map"] == m])
        if spot and spot[0]:
            out.append(f"{m.title()}: {spot[1]} kills from around {spot[0]}. Clear or utility it early.")

    if team_total_kills:
        out.append(f"The {weapon.title()} accounts for {n / team_total_kills:.1%} of {team}'s kills.")
    return out


# ---------- PDF ----------

def render_report(team, weapon, kills, team_total_kills, n_matches, events, fileobj):
    """Write the one-page PDF report to fileobj (a path or a binary file object)."""
    fig = plt.figure(figsize=(8.27, 11.69))  # A4 portrait, inches

    fig.text(0.06, 0.955, f"Scouting report: {team}", fontsize=20, weight="bold")
    span = f"{len(events)} events" if len(events) > 2 else ", ".join(events)
    fig.text(0.06, 0.93, f"{weapon.title()} usage · {n_matches} pro matches · {span}", fontsize=10, color="#555")

    # Headline numbers
    opening = int(kills["opening_kill"].astype(str).eq("True").sum())
    top = kills["killer"].value_counts()
    stats = [(f"{weapon.title()} kills", str(len(kills))), ("Opening kills", str(opening)),
             ("Main player", str(top.index[0])), ("Maps", str(kills["map"].nunique()))]
    for i, (label, value) in enumerate(stats):
        x = 0.06 + i * 0.23
        fig.text(x, 0.895, label, fontsize=9, color="#555")
        fig.text(x, 0.87, value, fontsize=16, weight="bold")

    # Findings
    fig.text(0.06, 0.835, "Key findings", fontsize=13, weight="bold")
    y = 0.81
    for line in findings(kills, team, weapon, team_total_kills):
        fig.text(0.07, y, "•  " + line, fontsize=9.5, wrap=True)
        y -= 0.024

    def table(x, top, title, headers, rows, widths):
        """Simple text table drawn straight on the figure; returns the y below it."""
        fig.text(x, top, title, fontsize=13, weight="bold")
        yy = top - 0.028
        for row, bold in [(headers, True)] + [(r, False) for r in rows]:
            cx = x
            for cell, cw in zip(row, widths):
                fig.text(cx, yy, str(cell), fontsize=9, weight="bold" if bold else "normal",
                         color="#333" if bold else "black")
                cx += cw
            yy -= 0.019
        return yy

    def side_counts(grp):
        o = int(grp["opening_kill"].astype(str).eq("True").sum())
        return o, int((grp["killer_side"] == "attacker").sum()), int((grp["killer_side"] == "defender").sum())

    # Player and map tables, side by side
    tables_top = y - 0.012
    p_rows = sorted(([name, len(g), *side_counts(g)] for name, g in kills.groupby("killer")), key=lambda r: -r[1])[:5]
    y1 = table(0.06, tables_top, "Players", ["Player", "Kills", "Open", "Att", "Def"], p_rows,
               [0.13, 0.065, 0.065, 0.055, 0.055])
    m_rows = []
    for m, g in sorted(kills.groupby("map"), key=lambda kv: -len(kv[1]))[:6]:
        spot = hot_spot(g)
        m_rows.append([m.title(), len(g), side_counts(g)[0], spot[0] if spot and spot[0] else "-"])
    y2 = table(0.5, tables_top, "Maps", ["Map", "Kills", "Open", "Most-used spot"], m_rows,
               [0.11, 0.065, 0.065, 0.2])

    # Heatmaps of the top 3 maps, square on the page
    top_maps = kills["map"].value_counts().index[:3]
    map_top = min(y1, y2) - 0.02
    width = 0.30
    height = width * fig.get_figwidth() / fig.get_figheight()
    height = min(height, map_top - 0.08)
    for i, m in enumerate(top_maps):
        mk = kills[kills["map"] == m].dropna(subset=["killer_x", "killer_y", "victim_x", "victim_y"])
        ax = fig.add_axes([0.035 + i * 0.32, map_top - height - 0.02, width, height])
        try:
            draw_on_ax(ax, m, mk.to_dict("records"), legend=False, scale=0.7)
        except KeyError:
            ax.axis("off")
        n_open = int(mk["opening_kill"].astype(str).eq("True").sum())
        ax.set_title(f"{m.title()}: {len(mk)} kills ({n_open} opening)", fontsize=9.5)

    fig.text(0.06, map_top - height - 0.045,
             "Cyan dot: where the shooter stood · gold star: opening kill · red cross: where the victim died · "
             "shading: most-used positions", fontsize=7.5, color="#555")
    fig.text(0.06, 0.02, "Match data: GRID. VALORANT is a trademark of Riot Games, Inc. Not endorsed by Riot Games.",
             fontsize=7, color="#888")

    fig.savefig(fileobj, format="pdf")
    plt.close(fig)


def report_bytes(team, weapon, kills, team_total_kills, n_matches, events):
    buf = io.BytesIO()
    render_report(team, weapon, kills, team_total_kills, n_matches, events, buf)
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--team", default="Cloud9", help='exact team name, e.g. "Cloud9 GC"')
    parser.add_argument("--weapon", default="operator")
    parser.add_argument("--out", help="PDF path (default output/reports/<team>_<weapon>.pdf)")
    args = parser.parse_args()

    team_ids = find_team_ids(args.team)
    if not team_ids:
        sys.exit(f'No VALORANT team named "{args.team}" in meta/teams.csv')
    team_id = sorted(team_ids)[0]

    def progress(i, total, s):
        print(f"[{i}/{total}] reading series {s['series_id']}", file=sys.stderr)

    all_kills = add_events(get_team_kills(team_id, progress))
    kills = all_kills[all_kills["weapon"] == args.weapon]
    if kills.empty:
        sys.exit(f"No {args.weapon} kills by {args.team}.")

    out = pathlib.Path(args.out or ROOT / "output" / "reports" / f"{args.team.replace(' ', '_')}_{args.weapon}.pdf")
    out.parent.mkdir(parents=True, exist_ok=True)
    render_report(args.team, args.weapon, kills, len(all_kills), all_kills["series_id"].nunique(),
                  sorted(all_kills["event"].dropna().unique()), out)
    for line in findings(kills, args.team, args.weapon, len(all_kills)):
        print("- " + line)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
