from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import matplotlib.path as mpath
import numpy as np
from matplotlib import cm, colors
from matplotlib.colors import LightSource, LinearSegmentedColormap
from matplotlib.ticker import MaxNLocator, FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datas"
TILES = DATA / "srtm_terrain_tiles"
BOUNDARIES = DATA / "seoul_jeju_boundaries.geojson"
OUTPUT = ROOT / "images"
NODATA = -32768


def load_tile(name: str) -> np.ndarray:
    path = TILES / f"{name}.hgt"
    values = np.fromfile(path, dtype=">i2")
    side = math.isqrt(values.size)
    if side * side != values.size:
        raise ValueError(f"Unexpected HGT dimensions: {path.name}")
    return values.reshape(side, side).astype(np.float32)


def polygon_area(ring) -> float:
    return abs(sum(
        ring[i][0] * ring[(i + 1) % len(ring)][1]
        - ring[(i + 1) % len(ring)][0] * ring[i][1]
        for i in range(len(ring))
    )) / 2


def get_region_geometry(features, name):
    feature = next(f for f in features if f["properties"].get("name") == name)
    geometry = feature["geometry"]
    if geometry["type"] == "Polygon":
        return geometry["coordinates"]
    # Jeju is a multipolygon. Keep only the largest polygon (Jeju main island),
    # excluding Chuja and the small offshore islands from the terrain extent.
    return max(geometry["coordinates"], key=lambda polygon: polygon_area(polygon[0]))


def tile_mosaic(region):
    if region == "seoul":
        west = load_tile("N37E126")
        east = load_tile("N37E127")
        return np.concatenate((west[:, :-1], east), axis=1), 126, 38
    return load_tile("N33E126"), 126, 34


def make_map(region, title_name, output_name, polygon):
    ring = polygon[0]
    longitudes = [point[0] for point in ring]
    latitudes = [point[1] for point in ring]
    padding = 0.012 if region == "seoul" else 0.014
    west_bound, east_bound = min(longitudes) - padding, max(longitudes) + padding
    south_bound, north_bound = min(latitudes) - padding, max(latitudes) + padding

    mosaic, tile_west, tile_north = tile_mosaic(region)
    step = 2
    row0 = max(0, int(math.floor((tile_north - north_bound) * 3600)))
    row1 = min(mosaic.shape[0], int(math.ceil((tile_north - south_bound) * 3600)) + 1)
    col0 = max(0, int(math.floor((west_bound - tile_west) * 3600)))
    col1 = min(mosaic.shape[1], int(math.ceil((east_bound - tile_west) * 3600)) + 1)
    elevation = mosaic[row0:row1:step, col0:col1:step]
    rows, cols = elevation.shape
    lons = tile_west + (col0 + np.arange(cols) * step) / 3600
    lats = tile_north - (row0 + np.arange(rows) * step) / 3600
    xx, yy = np.meshgrid(lons, lats)
    inside = mpath.Path(ring).contains_points(
        np.column_stack((xx.ravel(), yy.ravel())), radius=1e-7
    ).reshape(rows, cols)
    valid = inside & (elevation != NODATA)
    elevation = np.where(valid, elevation, 0).astype(np.float32)

    cmap = LinearSegmentedColormap.from_list(
        "city_island_terrain",
        ["#91ae85", "#a6b47d", "#cdb477", "#b18b5d", "#e5dac3"],
        N=256,
    )
    latitude_step_m = 30.87 * step
    longitude_step_m = latitude_step_m * math.cos(math.radians((south_bound + north_bound) / 2))
    shaded = LightSource(azdeg=315, altdeg=42).shade(
        elevation, cmap=cmap, vmin=0, vmax=2000,
        vert_exag=1.6, dx=longitude_step_m, dy=latitude_step_m,
        blend_mode="overlay",
    )
    rgba = np.dstack((shaded[..., :3], valid.astype(float)))

    font_path = Path(r"C:\Windows\Fonts\malgun.ttf")
    if font_path.exists():
        plt.rcParams["font.family"] = fm.FontProperties(fname=str(font_path)).get_name()
    plt.rcParams["axes.unicode_minus"] = False
    page_bg = "#FFFFFF"
    ink = "#111111"
    fig = plt.figure(figsize=(10.5, 7.4), facecolor=page_bg)
    ax = fig.add_axes([0.105, 0.17, 0.85, 0.78], facecolor=page_bg)
    ax.imshow(
        rgba, origin="upper",
        extent=(lons[0], lons[-1], lats[-1], lats[0]),
        interpolation="bilinear",
    )
    outline = np.asarray(ring)
    ax.plot(outline[:, 0], outline[:, 1], color="#38433b", linewidth=0.9, zorder=3)
    ax.set_xlim(west_bound, east_bound)
    ax.set_ylim(south_bound, north_bound)
    ax.set_aspect(1 / math.cos(math.radians((south_bound + north_bound) / 2)))
    ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.yaxis.set_major_locator(MaxNLocator(5))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.2f}°E"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.2f}°N"))
    ax.set_xlabel("\uacbd\ub3c4", color=ink, fontsize=11, labelpad=7)
    ax.set_ylabel("\uc704\ub3c4", color=ink, fontsize=11, labelpad=7)
    ax.tick_params(colors=ink, labelsize=9, length=3, width=0.7)
    for spine in ax.spines.values():
        spine.set_color("#858585")
        spine.set_linewidth(0.8)
    ax.grid(color="#000000", alpha=0.08, linewidth=0.5)

    scalar = cm.ScalarMappable(norm=colors.Normalize(0, 2000), cmap=cmap)
    scalar.set_array([])
    cax = fig.add_axes([0.20, 0.075, 0.60, 0.027])
    cbar = fig.colorbar(scalar, cax=cax, orientation="horizontal", ticks=[0, 500, 1000, 1500, 2000])
    cbar.set_label("\ud574\ubc1c\uace0\ub3c4 (m)", color=ink, fontsize=10, labelpad=5)
    cbar.ax.tick_params(colors=ink, labelsize=8, length=2)
    cbar.outline.set_edgecolor("#777777")
    fig.savefig(OUTPUT / output_name, dpi=170, facecolor=page_bg)
    plt.close(fig)
    print(f"Wrote {output_name} for {title_name}")


def main():
    OUTPUT.mkdir(exist_ok=True)
    features = json.loads(BOUNDARIES.read_text(encoding="utf-8"))["features"]
    seoul = get_region_geometry(features, "\uc11c\uc6b8\ud2b9\ubcc4\uc2dc")
    jeju = get_region_geometry(features, "\uc81c\uc8fc\ud2b9\ubcc4\uc790\uce58\ub3c4")
    make_map("seoul", "Seoul", "terrain_seoul_30m.png", seoul)
    make_map("jeju", "Jeju main island", "terrain_jeju_30m.png", jeju)


if __name__ == "__main__":
    main()
