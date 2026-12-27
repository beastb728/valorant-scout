"""VALORANT Scout: a Streamlit dashboard for scouting a team's sniper play.

Run:
    streamlit run app.py

Pick a team and a weapon in the sidebar. The first time a team is loaded its
match files are read (about 1 to 2 seconds per match) and the kills are cached
in output/cache/, so later loads are instant. That cache is derived from the
licensed GRID data and is ignored by git.
"""

import csv
import pathlib

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from PIL import Image

from config import DATA_DIR
from list_c9_matches import read_csv
from minimap import map_image_path, to_minimap
from operator_kills import collect_kills
from report import findings, report_bytes

ROOT = pathlib.Path(__file__).resolve().parent
CACHE_DIR = ROOT / "output" / "cache"
SNIPERS = ["operator", "outlaw", "marshal"]
OTHER_WEAPONS = ["vandal", "phantom", "sheriff", "guardian", "ghost", "spectre", "judge", "odin"]

st.set_page_config(page_title="VALORANT Scout", layout="wide")


# ---------- data ----------

@st.cache_data
def team_list():
    """VALORANT teams with at least one match, most-played first: [(name, team_id), ...]."""
    rows = [r for r in read_csv(DATA_DIR / "meta" / "teams.csv") if r["title"] == "val"]
    rows.sort(key=lambda r: -int(r["series_count"] or 0))
    return [(r["name"], r["team_id"], int(r["series_count"] or 0)) for r in rows if int(r["series_count"] or 0) > 0]


def load_team_kills(team_name, team_id):
    """All kills by one team (every weapon), from the disk cache or by reading the match files."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"kills_{team_id}.csv"
    if cache.exists():
        return pd.read_csv(cache)

    bar = st.progress(0.0, text=f"Reading {team_name}'s matches for the first time...")

    def progress(i, total, s):
        bar.progress(i / total, text=f"Reading match {i}/{total}: {s['teams']}")

    kills, _ = collect_kills({team_id}, weapon=None, progress=progress)
    bar.empty()
    df = pd.DataFrame(kills)
    if df.empty:
        df = pd.DataFrame(columns=["series_id", "game_id", "map", "round", "weapon", "time", "killer", "killer_side",
                                   "killer_x", "killer_y", "victim", "victim_x", "victim_y", "opening_kill"])
    df.to_csv(cache, index=False, quoting=csv.QUOTE_MINIMAL)
    return df


@st.cache_data
def cached_team_kills(team_name, team_id):
    return load_team_kills(team_name, team_id)


@st.cache_data
def series_events():
    """series_id -> event name, for the match filter."""
    return {r["series_id"]: r["event"] for r in read_csv(DATA_DIR / "val" / "series.csv")}


# ---------- charts ----------

def map_figure(map_name, kills):
    img = Image.open(map_image_path(map_name))
    w, h = img.size

    def to_px(xs, ys):
        pts = [to_minimap(map_name, x, y) for x, y in zip(xs, ys)]
        return [u * w for u, _ in pts], [v * h for _, v in pts]

    kx, ky = to_px(kills["killer_x"], kills["killer_y"])
    vx, vy = to_px(kills["victim_x"], kills["victim_y"])
    opening = kills["opening_kill"].astype(bool).tolist()
    hover = [
        f"<b>{k}</b> killed {v}<br>Round {r} · {side}<br>{'Opening kill' if o else ''}"
        for k, v, r, side, o in zip(kills["killer"], kills["victim"], kills["round"], kills["killer_side"], opening)
    ]

    fig = go.Figure()
    fig.add_layout_image(dict(source=img, x=0, y=0, xref="x", yref="y", sizex=w, sizey=h,
                              sizing="stretch", layer="below"))
    if len(kx) >= 3:
        fig.add_trace(go.Histogram2dContour(
            x=kx, y=ky, colorscale="Inferno", showscale=False, opacity=0.45, ncontours=12,
            contours=dict(coloring="fill", showlines=False), hoverinfo="skip", nbinsx=40, nbinsy=40,
        ))
        # Make the lowest contour band transparent so only real clusters are shaded.
        fig.data[-1].colorscale = [[0, "rgba(0,0,0,0)"], [0.15, "rgba(0,0,0,0)"]] + [
            [s, c] for s, c in [[0.3, "#3b0f70"], [0.55, "#b5367a"], [0.8, "#fb8761"], [1.0, "#fcfdbf"]]
        ]

    line_x, line_y = [], []
    for a, b, c, d in zip(kx, ky, vx, vy):
        line_x += [a, c, None]
        line_y += [b, d, None]
    fig.add_trace(go.Scatter(x=line_x, y=line_y, mode="lines", line=dict(color="rgba(255,255,255,0.35)", width=1),
                             hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=vx, y=vy, mode="markers", name="Victim died",
                             marker=dict(symbol="x", size=9, color="#ff4655"), text=hover, hoverinfo="text"))
    fig.add_trace(go.Scatter(x=[x for x, o in zip(kx, opening) if not o], y=[y for y, o in zip(ky, opening) if not o],
                             mode="markers", name="Sniper stood",
                             marker=dict(size=10, color="#00e5ff", line=dict(color="black", width=1)),
                             text=[t for t, o in zip(hover, opening) if not o], hoverinfo="text"))
    fig.add_trace(go.Scatter(x=[x for x, o in zip(kx, opening) if o], y=[y for y, o in zip(ky, opening) if o],
                             mode="markers", name="Opening kill",
                             marker=dict(symbol="star", size=16, color="#ffd700", line=dict(color="black", width=1)),
                             text=[t for t, o in zip(hover, opening) if o], hoverinfo="text"))

    fig.update_xaxes(range=[0, w], visible=False, constrain="domain")
    fig.update_yaxes(range=[h, 0], visible=False, scaleanchor="x")
    fig.update_layout(height=720, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=-0.02))
    return fig


# ---------- page ----------

teams = team_list()
names = [t[0] for t in teams]
default_team = names.index("Cloud9") if "Cloud9" in names else 0

with st.sidebar:
    st.header("Scout settings")
    team_name = st.selectbox("Opponent team", names, index=default_team,
                             format_func=lambda n: f"{n} ({dict((t[0], t[2]) for t in teams)[n]} matches)")
    team_id = dict((t[0], t[1]) for t in teams)[team_name]
    weapon = st.selectbox("Weapon", SNIPERS + OTHER_WEAPONS, index=0)

all_kills = cached_team_kills(team_name, team_id)
events = series_events()
all_kills["event"] = all_kills["series_id"].astype(str).map(events)

with st.sidebar:
    event_options = sorted(all_kills["event"].dropna().unique())
    chosen_events = st.multiselect("Events", event_options, default=event_options)
    side = st.radio("Side", ["Both", "Attack", "Defense"], horizontal=True)

kills = all_kills[(all_kills["weapon"] == weapon) & (all_kills["event"].isin(chosen_events))]
if side != "Both":
    kills = kills[kills["killer_side"] == ("attacker" if side == "Attack" else "defender")]

st.title(f"VALORANT Scout: {team_name}")
st.caption(f"{weapon.title()} kills from {all_kills['series_id'].nunique()} professional matches. Data: GRID.")

if kills.empty:
    st.info(f"No {weapon} kills by {team_name} with these filters.")
    st.stop()

# Headline numbers
team_kills_total = len(all_kills[all_kills["event"].isin(chosen_events)])
top = kills["killer"].value_counts()
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"{weapon.title()} kills", len(kills))
c2.metric("Opening kills", int(kills["opening_kill"].astype(bool).sum()))
c3.metric("Main player", top.index[0], f"{top.iloc[0] / len(kills):.0%} of kills", delta_color="off")
c4.metric("Share of team kills", f"{len(kills) / max(team_kills_total, 1):.1%}")

with st.expander("Key findings", expanded=True):
    for line in findings(kills, team_name, weapon, team_kills_total):
        st.markdown(f"- {line}")

with st.sidebar:
    st.divider()
    pdf = report_bytes(team_name, weapon, kills, team_kills_total,
                       all_kills[all_kills["event"].isin(chosen_events)]["series_id"].nunique(), sorted(chosen_events))
    st.download_button("Download scouting report (PDF)", data=pdf, mime="application/pdf",
                       file_name=f"{team_name.replace(' ', '_')}_{weapon}_report.pdf", width="stretch")

left, right = st.columns([3, 2])

with right:
    st.subheader("Players")
    by_player = kills.groupby("killer").agg(
        kills=("killer", "size"),
        opening=("opening_kill", lambda s: int(s.astype(bool).sum())),
        attack=("killer_side", lambda s: int((s == "attacker").sum())),
        defense=("killer_side", lambda s: int((s == "defender").sum())),
    ).sort_values("kills", ascending=False)
    st.dataframe(by_player, width="stretch")

    st.subheader("Maps")
    by_map = kills.groupby("map").agg(
        kills=("map", "size"),
        opening=("opening_kill", lambda s: int(s.astype(bool).sum())),
        attack=("killer_side", lambda s: int((s == "attacker").sum())),
        defense=("killer_side", lambda s: int((s == "defender").sum())),
    ).sort_values("kills", ascending=False)
    st.dataframe(by_map, width="stretch")

with left:
    map_choice = st.selectbox("Map", by_map.index.tolist())
    players = ["All"] + kills[kills["map"] == map_choice]["killer"].value_counts().index.tolist()
    player_choice = st.radio("Player", players, horizontal=True)
    view = kills[kills["map"] == map_choice]
    if player_choice != "All":
        view = view[view["killer"] == player_choice]
    view = view.dropna(subset=["killer_x", "killer_y", "victim_x", "victim_y"])
    try:
        st.plotly_chart(map_figure(map_choice, view), width="stretch")
    except KeyError:
        st.warning(f"No minimap available for {map_choice}.")

st.subheader("Kill log")
st.dataframe(
    kills[["event", "map", "round", "killer", "killer_side", "victim", "opening_kill", "time"]]
    .sort_values("time", ascending=False),
    width="stretch", hide_index=True,
)
