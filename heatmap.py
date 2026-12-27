"""Draw kill-position heatmaps on each map's minimap.

Reads the CSV written by operator_kills.py and saves one PNG per map. Each
image shows where the killer stood (density shading plus dots), where the
victim died (crosses), and a faint line for each kill. Opening kills are
highlighted.

Usage:
    python operator_kills.py --csv output/c9_operator.csv
    python heatmap.py output/c9_operator.csv
    python heatmap.py output/c9_operator.csv --player OXY --map pearl
"""

import argparse
import csv
import pathlib
import sys
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np

from minimap import map_image_path, to_minimap


def load_kills(csv_path, player=None, map_name=None):
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if player:
        rows = [r for r in rows if r["killer"].lower() == player.lower()]
    if map_name:
        rows = [r for r in rows if r["map"].lower() == map_name.lower()]
    return [r for r in rows if r["killer_x"] and r["victim_x"]]


def draw_on_ax(ax, map_name, kills, legend=True, scale=1.0):
    """Draw one map's minimap and its kills onto a matplotlib axis.

    kills is a list of dicts with killer_x/y, victim_x/y and opening_kill
    (values may be strings from a CSV or numbers/bools from pandas).
    """
    img = mpimg.imread(map_image_path(map_name))
    h, w = img.shape[:2]

    def px(x, y):
        u, v = to_minimap(map_name, float(x), float(y))
        return u * w, v * h

    killers = np.array([px(k["killer_x"], k["killer_y"]) for k in kills])
    victims = np.array([px(k["victim_x"], k["victim_y"]) for k in kills])
    opening = np.array([str(k["opening_kill"]) == "True" for k in kills])

    ax.imshow(img, extent=(0, w, h, 0))
    if len(killers) >= 3:
        # Smooth density of killer positions, so clusters stand out even with overlapping dots.
        density = _gaussian_density(killers, w, h)
        density = np.ma.masked_where(density < density.max() * 0.12, density)
        ax.imshow(density, extent=(0, w, h, 0), cmap="inferno", alpha=0.6, interpolation="bilinear")

    for (kx, ky), (vx, vy) in zip(killers, victims):
        ax.plot([kx, vx], [ky, vy], color="white", alpha=0.25, linewidth=0.8 * scale)
    ax.scatter(victims[:, 0], victims[:, 1], marker="x", s=28 * scale, color="#ff4655", linewidths=1.4 * scale, label="victim died")
    ax.scatter(killers[~opening, 0], killers[~opening, 1], s=34 * scale, color="#00e5ff", edgecolors="black", linewidths=0.5, label="killer stood")
    if opening.any():
        ax.scatter(killers[opening, 0], killers[opening, 1], s=70 * scale, marker="*", color="#ffd700", edgecolors="black", linewidths=0.5, label="opening kill")

    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")
    if legend:
        ax.legend(loc="lower left", fontsize=8 * scale, framealpha=0.8)


def draw_map(map_name, kills, title, out_path):
    fig, ax = plt.subplots(figsize=(8, 8), dpi=120)
    draw_on_ax(ax, map_name, kills)
    ax.set_title(title, fontsize=12)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def _gaussian_density(points, w, h, grid=200, sigma_frac=0.025):
    """Smooth density: a Gaussian bump at each point, summed on a grid x grid raster.

    sigma_frac is the bump width as a fraction of the image (2.5% looks right for
    a few dozen kills). Returns an array indexed [row, col] covering the image.
    """
    xs = np.linspace(0, w, grid)
    ys = np.linspace(0, h, grid)
    gx, gy = np.meshgrid(xs, ys)
    sigma = sigma_frac * max(w, h)
    density = np.zeros_like(gx)
    for px_, py_ in points:
        density += np.exp(-((gx - px_) ** 2 + (gy - py_) ** 2) / (2 * sigma**2))
    return density


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", help="kills CSV from operator_kills.py")
    parser.add_argument("--player", help="only this killer")
    parser.add_argument("--map", help="only this map, e.g. pearl")
    parser.add_argument("--out", default="output/heatmaps", help="folder for the PNGs (keep it in output/)")
    args = parser.parse_args()

    kills = load_kills(args.csv, args.player, args.map)
    if not kills:
        sys.exit("No kills match those filters.")

    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    label = pathlib.Path(args.csv).stem + (f"_{args.player}" if args.player else "")

    by_map = defaultdict(list)
    for k in kills:
        by_map[k["map"]].append(k)

    for map_name, map_kills in sorted(by_map.items(), key=lambda kv: -len(kv[1])):
        n_open = sum(k["opening_kill"] == "True" for k in map_kills)
        who = args.player or "all players"
        title = f"{map_name.title()}: {len(map_kills)} kills ({n_open} opening), {who}"
        out_path = out_dir / f"{label}_{map_name}.png"
        try:
            draw_map(map_name, map_kills, title, out_path)
        except KeyError as e:
            print(f"skipped {map_name}: {e}", file=sys.stderr)
            continue
        print(f"saved {out_path}")


if __name__ == "__main__":
    main()
