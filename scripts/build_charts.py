"""
build_charts.py

Generates five simple, pandas/matplotlib-style SVG charts from
data/clean/chart_data.json and saves them into charts/:

  charts/solar-battery.svg
  charts/heat-pumps.svg
  charts/neighborhoods.svg
  charts/stacking.svg
  charts/turnaround.svg

Run directly with:  python3 scripts/build_charts.py
Also called automatically at the end of clean_permits.py.
Uses only Python's standard library.
"""

from html import escape
import json
from pathlib import Path

DEFAULT_DATA_PATH = Path("data/clean/chart_data.json")
DEFAULT_OUT_DIR = Path("charts")

SVG_WIDTH = 640

# Standard matplotlib tab10 colors
C_BLUE = "#1f77b4"
C_ORANGE = "#ff7f0e"
C_GREEN = "#2ca02c"
C_RED = "#d62728"
C_GRAY = "#7f7f7f"

SVG_STYLE = """
svg {
  font-family: "DejaVu Sans", Arial, Helvetica, sans-serif;
  background: #ffffff;
}
.title { font-size: 13px; fill: #000000; }
.subplot-title { font-size: 11.5px; fill: #000000; }
.axis-label { font-size: 11px; fill: #000000; }
.tick-label { font-size: 9.5px; fill: #000000; }
.spine { fill: none; stroke: #000000; stroke-width: 0.8; }
.tick { stroke: #000000; stroke-width: 0.8; }
.grid { stroke: #d3d3d3; stroke-width: 0.7; stroke-dasharray: 3 3; }
.ref-line { stroke: #555555; stroke-width: 1; stroke-dasharray: 4 3; }
.anno { font-size: 9px; fill: #333333; }
.bar-label { font-size: 9px; fill: #000000; }
.pt-label { font-size: 8.5px; fill: #222222; }
.legend-box { fill: #ffffff; fill-opacity: 0.9; stroke: #cccccc; stroke-width: 0.8; }
.legend-text { font-size: 9.5px; fill: #000000; }
.note { font-size: 8.5px; fill: #555555; }
""".strip()


def esc(value):
    return escape(str(value), quote=True)


def fmt(value):
    return f"{int(value):,}"


def wrap_svg(width, height, title, aria_label, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria_label)}">\n'
        f'  <title>{esc(title)}</title>\n'
        f'  <defs>\n'
        f'    <style>{SVG_STYLE}</style>\n'
        f'  </defs>\n'
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff" />\n'
        f'  {body}\n'
        f'</svg>\n'
    )


def render_legend_box(x, y, items, box_width=None):
    """Render a classic matplotlib rectangular legend box."""
    row_h = 16
    pad_x = 8
    pad_y = 6
    if box_width is None:
        max_chars = max(len(item["label"]) for item in items)
        box_width = pad_x * 2 + 22 + round(max_chars * 5.6)
    box_h = pad_y * 2 + len(items) * row_h - 3
    parts = [
        f'<rect class="legend-box" x="{x:.1f}" y="{y:.1f}" width="{box_width:.1f}" height="{box_h:.1f}" rx="3" />'
    ]
    for i, item in enumerate(items):
        cy = y + pad_y + i * row_h + 6
        kind = item.get("kind", "rect")
        if kind == "line":
            parts.append(
                f'<line x1="{x + pad_x:.1f}" x2="{x + pad_x + 15:.1f}" y1="{cy:.1f}" y2="{cy:.1f}" '
                f'stroke="{item["color"]}" stroke-width="1.3" stroke-dasharray="4 3" />'
            )
        elif kind == "dot":
            parts.append(
                f'<circle cx="{x + pad_x + 7.5:.1f}" cy="{cy:.1f}" r="3.4" '
                f'fill="{item["color"]}" fill-opacity="0.8" />'
            )
        else:
            parts.append(
                f'<rect x="{x + pad_x:.1f}" y="{cy - 4:.1f}" width="14" height="8" fill="{item["color"]}" />'
            )
        parts.append(
            f'<text class="legend-text" x="{x + pad_x + 20:.1f}" y="{cy + 3.2:.1f}">{esc(item["label"])}</text>'
        )
    return "".join(parts)


def build_solar_battery(data):
    rows = [r for r in data["annual"] if r["year"] >= 2015]
    height = 400
    pad_l, pad_r, pad_t, pad_b = 64, 20, 38, 66
    plot_w = SVG_WIDTH - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    base_y = pad_t + plot_h
    max_y = 1200
    slot_w = plot_w / len(rows)
    bar_w = slot_w * 0.62

    def y_pos(v):
        return pad_t + plot_h - (v / max_y) * plot_h

    parts = [
        f'<text class="title" x="{pad_l + plot_w / 2:.1f}" y="22" text-anchor="middle">'
        f'SF Residential Solar &amp; Battery Permits (2015–2026*)</text>'
    ]

    for tick in (0, 200, 400, 600, 800, 1000, 1200):
        y = y_pos(tick)
        if 0 < tick < max_y:
            parts.append(f'<line class="grid" x1="{pad_l}" x2="{pad_l + plot_w}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<line class="tick" x1="{pad_l - 4}" x2="{pad_l}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<text class="tick-label" x="{pad_l - 7}" y="{y + 3.2:.1f}" text-anchor="end">{fmt(tick)}</text>')

    idx_2023 = next((i for i, r in enumerate(rows) if r["year"] == 2023), -1)
    if idx_2023 >= 0:
        x_nem = pad_l + idx_2023 * slot_w + slot_w * 0.12
        parts.append(f'<line class="ref-line" x1="{x_nem:.1f}" x2="{x_nem:.1f}" y1="{pad_t}" y2="{base_y}" />')
        parts.append(
            f'<text class="anno" x="{x_nem - 5:.1f}" y="{pad_t + 14:.1f}" text-anchor="end">NEM 3.0 (Apr 2023)</text>'
        )

    for i, r in enumerate(rows):
        cx = pad_l + (i + 0.5) * slot_w
        x = cx - bar_w / 2
        acc = 0
        for val, fill in (
            (r["solar_only"], C_BLUE),
            (r["solar_battery"], C_ORANGE),
            (r["battery_standalone"], C_GREEN),
        ):
            if not val:
                continue
            y_top = y_pos(acc + val)
            y_bot = y_pos(acc)
            h = max(0.8, y_bot - y_top)
            parts.append(f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{fill}" />')
            acc += val

        parts.append(f'<line class="tick" x1="{cx:.1f}" x2="{cx:.1f}" y1="{base_y}" y2="{base_y + 4}" />')
        yr_label = f'{r["year"]}*' if r["incomplete"] else str(r["year"])
        parts.append(f'<text class="tick-label" x="{cx:.1f}" y="{base_y + 15}" text-anchor="middle">{yr_label}</text>')

    parts.append(f'<rect class="spine" x="{pad_l}" y="{pad_t}" width="{plot_w}" height="{plot_h}" />')
    parts.append(
        f'<text class="axis-label" x="{pad_l + plot_w / 2:.1f}" y="{base_y + 34}" text-anchor="middle">Year</text>'
    )
    mid_y = pad_t + plot_h / 2
    parts.append(
        f'<text class="axis-label" x="18" y="{mid_y:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {mid_y:.1f})">Permits</text>'
    )

    parts.append(
        render_legend_box(
            pad_l + 10,
            pad_t + 8,
            [
                {"color": C_BLUE, "label": "Solar only"},
                {"color": C_ORANGE, "label": "Solar + battery"},
                {"color": C_GREEN, "label": "Standalone battery"},
            ],
        )
    )

    parts.append(
        f'<text class="note" x="{pad_l}" y="{height - 10}">'
        f'*2026 partial (through Dec 9; online EW electrical permits stopped Aug 28).</text>'
    )

    return wrap_svg(
        width=SVG_WIDTH,
        height=height,
        title="SF Residential Solar & Battery Permits (2015–2026*)",
        aria_label=(
            "Stacked bar chart of residential solar and battery permits from 2015 to 2026 "
            "showing solar plus battery permits rising sharply after NEM 3.0 in 2023"
        ),
        body="".join(parts),
    )


def build_heat_pumps(data):
    rows = [r for r in data["annual"] if r["year"] >= 2015]
    height = 400
    pad_l, pad_r, pad_t, pad_b = 58, 20, 38, 66
    plot_w = SVG_WIDTH - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    base_y = pad_t + plot_h
    max_y = 350
    slot_w = plot_w / len(rows)
    bar_w = slot_w * 0.62

    def y_pos(v):
        return pad_t + plot_h - (v / max_y) * plot_h

    parts = [
        f'<text class="title" x="{pad_l + plot_w / 2:.1f}" y="22" text-anchor="middle">'
        f'SF Residential Heat Pump Permits by Type (2015–2026*)</text>'
    ]

    for tick in (0, 50, 100, 150, 200, 250, 300, 350):
        y = y_pos(tick)
        if 0 < tick < max_y:
            parts.append(f'<line class="grid" x1="{pad_l}" x2="{pad_l + plot_w}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<line class="tick" x1="{pad_l - 4}" x2="{pad_l}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<text class="tick-label" x="{pad_l - 7}" y="{y + 3.2:.1f}" text-anchor="end">{fmt(tick)}</text>')

    for i, r in enumerate(rows):
        cx = pad_l + (i + 0.5) * slot_w
        x = cx - bar_w / 2
        acc = 0
        for val, fill in (
            (r["hp_hvac"], C_BLUE),
            (r["hp_water_heater"], C_ORANGE),
            (r["hp_both"], C_GREEN),
            (r["hp_unspecified"], C_GRAY),
        ):
            if not val:
                continue
            y_top = y_pos(acc + val)
            y_bot = y_pos(acc)
            h = max(0.8, y_bot - y_top)
            parts.append(f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{fill}" />')
            acc += val

        parts.append(f'<line class="tick" x1="{cx:.1f}" x2="{cx:.1f}" y1="{base_y}" y2="{base_y + 4}" />')
        yr_label = f'{r["year"]}*' if r["incomplete"] else str(r["year"])
        parts.append(f'<text class="tick-label" x="{cx:.1f}" y="{base_y + 15}" text-anchor="middle">{yr_label}</text>')

    parts.append(f'<rect class="spine" x="{pad_l}" y="{pad_t}" width="{plot_w}" height="{plot_h}" />')
    parts.append(
        f'<text class="axis-label" x="{pad_l + plot_w / 2:.1f}" y="{base_y + 34}" text-anchor="middle">Year</text>'
    )
    mid_y = pad_t + plot_h / 2
    parts.append(
        f'<text class="axis-label" x="18" y="{mid_y:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {mid_y:.1f})">Permits</text>'
    )

    parts.append(
        render_legend_box(
            pad_l + 10,
            pad_t + 8,
            [
                {"color": C_BLUE, "label": "Space HVAC"},
                {"color": C_ORANGE, "label": "Water heater"},
                {"color": C_GREEN, "label": "HVAC & water"},
                {"color": C_GRAY, "label": "Not specified"},
            ],
        )
    )

    parts.append(
        f'<text class="note" x="{pad_l}" y="{height - 10}">'
        f'*2026 partial (online EW electrical permits ended Sept 8; standalone PM/PMW permits excluded).</text>'
    )

    return wrap_svg(
        width=SVG_WIDTH,
        height=height,
        title="SF Residential Heat Pump Permits by Type (2015–2026*)",
        aria_label=(
            "Stacked bar chart of residential heat pump permits from 2015 to 2026 "
            "broken down into space HVAC, water heater, both, and not specified"
        ),
        body="".join(parts),
    )


def build_neighborhoods(data):
    nbs = data["neighborhoods"]
    height = 420
    pad_l, pad_r, pad_t, pad_b = 58, 22, 38, 66
    plot_w = SVG_WIDTH - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    base_y = pad_t + plot_h
    max_x, max_y = 1800, 120

    def x_pos(v):
        return pad_l + (v / max_x) * plot_w

    def y_pos(v):
        return pad_t + plot_h - (v / max_y) * plot_h

    parts = [
        f'<text class="title" x="{pad_l + plot_w / 2:.1f}" y="22" text-anchor="middle">'
        f'Solar vs. Heat Pump Permits by Neighborhood (2003–2026)</text>'
    ]

    for ty in (0, 20, 40, 60, 80, 100, 120):
        y = y_pos(ty)
        if 0 < ty < max_y:
            parts.append(f'<line class="grid" x1="{pad_l}" x2="{pad_l + plot_w}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<line class="tick" x1="{pad_l - 4}" x2="{pad_l}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<text class="tick-label" x="{pad_l - 7}" y="{y + 3.2:.1f}" text-anchor="end">{ty}</text>')

    for tx in (0, 300, 600, 900, 1200, 1500, 1800):
        x = x_pos(tx)
        if 0 < tx < max_x:
            parts.append(f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="{pad_t}" y2="{base_y}" />')
        parts.append(f'<line class="tick" x1="{x:.1f}" x2="{x:.1f}" y1="{base_y}" y2="{base_y + 4}" />')
        parts.append(f'<text class="tick-label" x="{x:.1f}" y="{base_y + 15}" text-anchor="middle">{fmt(tx)}</text>')

    total_sol = sum(d["solar"] for d in nbs)
    total_hp = sum(d["heat_pump"] for d in nbs)
    ratio = total_hp / total_sol
    ref_max_solar = min(max_x, max_y / ratio)
    parts.append(
        f'<line class="ref-line" x1="{x_pos(0):.1f}" y1="{y_pos(0):.1f}" '
        f'x2="{x_pos(ref_max_solar):.1f}" y2="{y_pos(ref_max_solar * ratio):.1f}" />'
    )

    for nb in nbs:
        parts.append(
            f'<circle cx="{x_pos(nb["solar"]):.1f}" cy="{y_pos(nb["heat_pump"]):.1f}" '
            f'r="3.8" fill="{C_BLUE}" fill-opacity="0.8" />'
        )

    labels = {
        "West of Twin Peaks": (-6, -7, "end", "West of Twin Peaks"),
        "Sunset/Parkside": (-6, 11, "end", "Sunset/Parkside"),
        "Bernal Heights": (-7, -4, "end", "Bernal Heights"),
        "Noe Valley": (-7, 4, "end", "Noe Valley"),
        "Mission": (-6, -4, "end", "Mission"),
        "Castro/Upper Market": (-6, 3, "end", "Castro/Upper Market"),
        "Inner Sunset": (6, -2, "start", "Inner Sunset"),
        "Outer Richmond": (7, 6, "start", "Outer Richmond"),
        "Bayview Hunters Point": (6, 3, "start", "Bayview"),
        "Excelsior": (-6, -6, "end", "Excelsior"),
        "Oceanview/Merced/Ingleside": (6, 7, "start", "OMI"),
        "Potrero Hill": (-6, 2, "end", "Potrero Hill"),
        "Financial District/South Beach": (6, 3, "start", "FiDi / South Beach*"),
    }

    for nb in nbs:
        cfg = labels.get(nb["name"])
        if not cfg:
            continue
        dx, dy, anchor, text = cfg
        cx = x_pos(nb["solar"])
        cy = y_pos(nb["heat_pump"])
        parts.append(
            f'<text class="pt-label" x="{cx + dx:.1f}" y="{cy + dy:.1f}" text-anchor="{anchor}">{esc(text)}</text>'
        )

    parts.append(f'<rect class="spine" x="{pad_l}" y="{pad_t}" width="{plot_w}" height="{plot_h}" />')
    parts.append(
        f'<text class="axis-label" x="{pad_l + plot_w / 2:.1f}" y="{base_y + 34}" text-anchor="middle">'
        f'Solar PV permits</text>'
    )
    mid_y = pad_t + plot_h / 2
    parts.append(
        f'<text class="axis-label" x="18" y="{mid_y:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {mid_y:.1f})">Heat pump permits</text>'
    )

    parts.append(
        render_legend_box(
            pad_l + plot_w - 196,
            base_y - 48,
            [
                {"kind": "dot", "color": C_BLUE, "label": "Neighborhood"},
                {"kind": "line", "color": "#555555", "label": "Citywide avg (~9 HP / 100 solar)"},
            ],
            box_width=188,
        )
    )

    parts.append(
        f'<text class="note" x="{pad_l}" y="{height - 10}">'
        f'Raw permit counts (not normalized by housing units). *Includes some mixed-use/commercial electrical filings.</text>'
    )

    return wrap_svg(
        width=SVG_WIDTH,
        height=height,
        title="Solar vs. Heat Pump Permits by Neighborhood (2003–2026)",
        aria_label=(
            "Scatter plot of solar PV permits versus heat pump permits across San Francisco neighborhoods "
            "with a dashed citywide average line"
        ),
        body="".join(parts),
    )


def _render_simple_bar_panel(x0, y0, w, h, title, bars, max_y, ticks, y_label):
    base_y = y0 + h

    def y_pos(v):
        return y0 + h - (v / max_y) * h

    parts = [
        f'<text class="subplot-title" x="{x0 + w / 2:.1f}" y="{y0 - 8}" text-anchor="middle">{esc(title)}</text>'
    ]

    for tick in ticks:
        y = y_pos(tick)
        if 0 < tick < max_y:
            parts.append(f'<line class="grid" x1="{x0}" x2="{x0 + w}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<line class="tick" x1="{x0 - 4}" x2="{x0}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<text class="tick-label" x="{x0 - 7}" y="{y + 3.2:.1f}" text-anchor="end">{fmt(tick)}</text>')

    slot_w = w / len(bars)
    bar_w = min(56.0, slot_w * 0.52)
    for i, item in enumerate(bars):
        cx = x0 + (i + 0.5) * slot_w
        bx = cx - bar_w / 2
        y_top = y_pos(item["value"])
        bh = max(1.0, base_y - y_top)
        parts.append(f'<rect x="{bx:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" fill="{item["color"]}" />')
        parts.append(
            f'<text class="bar-label" x="{cx:.1f}" y="{y_top - 5:.1f}" text-anchor="middle">{esc(item["val_label"])}</text>'
        )
        parts.append(f'<line class="tick" x1="{cx:.1f}" x2="{cx:.1f}" y1="{base_y}" y2="{base_y + 4}" />')
        parts.append(f'<text class="tick-label" x="{cx:.1f}" y="{base_y + 15}" text-anchor="middle">{esc(item["label"])}</text>')

    parts.append(f'<rect class="spine" x="{x0}" y="{y0}" width="{w}" height="{h}" />')
    if y_label:
        mid_y = y0 + h / 2
        parts.append(
            f'<text class="axis-label" x="{x0 - 40}" y="{mid_y:.1f}" text-anchor="middle" '
            f'transform="rotate(-90 {x0 - 40} {mid_y:.1f})">{esc(y_label)}</text>'
        )
    return "".join(parts)


def build_stacking(data):
    s = data["stacking"]
    height = 350
    hp_only = s["hp_addresses"] - s["both_addresses"]
    both_pct = s["hp_with_solar_pct"]
    hp_only_pct = round(100 - both_pct, 1)

    p_sol_first = round((100 * s["solar_first"]) / s["both_addresses"])
    p_same = round((100 * s["same_year"]) / s["both_addresses"])
    p_hp_first = 100 - p_sol_first - p_same

    parts = [
        f'<text class="title" x="{SVG_WIDTH / 2:.1f}" y="22" text-anchor="middle">'
        f'Electrification Stacking at the Same Address</text>'
    ]

    parts.append(
        _render_simple_bar_panel(
            x0=58,
            y0=58,
            w=240,
            h=236,
            title=f'All Heat Pump Addresses (n={fmt(s["hp_addresses"])})',
            bars=[
                {"label": "Heat pump only", "value": hp_only, "val_label": f"{fmt(hp_only)} ({hp_only_pct}%)", "color": C_BLUE},
                {"label": "Solar + heat pump", "value": s["both_addresses"], "val_label": f'{fmt(s["both_addresses"])} ({both_pct}%)', "color": C_ORANGE},
            ],
            max_y=1000,
            ticks=(0, 200, 400, 600, 800, 1000),
            y_label="Addresses",
        )
    )

    parts.append(
        _render_simple_bar_panel(
            x0=366,
            y0=58,
            w=252,
            h=236,
            title=f'Order for Homes with Both (n={fmt(s["both_addresses"])})',
            bars=[
                {"label": "Solar first", "value": s["solar_first"], "val_label": f'{s["solar_first"]} ({p_sol_first}%)', "color": C_BLUE},
                {"label": "Same year", "value": s["same_year"], "val_label": f'{s["same_year"]} ({p_same}%)', "color": C_BLUE},
                {"label": "HP first", "value": s["hp_first"], "val_label": f'{s["hp_first"]} ({p_hp_first}%)', "color": C_BLUE},
            ],
            max_y=250,
            ticks=(0, 50, 100, 150, 200, 250),
            y_label="",
        )
    )

    return wrap_svg(
        width=SVG_WIDTH,
        height=height,
        title="Electrification Stacking at the Same Address",
        aria_label="Two side-by-side bar charts showing 27.7% of heat pump addresses also have solar, with 63% adding solar first",
        body="".join(parts),
    )


def build_turnaround(data):
    by_label = {r["label"]: r for r in data["turnaround"]}
    ordered = [
        ("Heat pump (electrical)", by_label["Heat pump — electrical"]),
        ("Solar (electrical)", by_label["Solar — electrical (EW / SolarAPP+)"]),
        ("Solar (building)", by_label["Solar — building (S-prefix / OTC)"]),
        ("Heat pump (building)", by_label["Heat pump — building"]),
    ]

    height = 360
    pad_l, pad_r, pad_t, pad_b = 148, 28, 38, 66
    plot_w = SVG_WIDTH - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    base_y = pad_t + plot_h
    max_x = 250

    def x_pos(v):
        return pad_l + (v / max_x) * plot_w

    parts = [
        f'<text class="title" x="{pad_l + plot_w / 2:.1f}" y="22" text-anchor="middle">'
        f'Median Permit Turnaround Time (2022–2026)</text>'
    ]

    for tick in (0, 50, 100, 150, 200, 250):
        x = x_pos(tick)
        if 0 < tick < max_x:
            parts.append(f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="{pad_t}" y2="{base_y}" />')
        parts.append(f'<line class="tick" x1="{x:.1f}" x2="{x:.1f}" y1="{base_y}" y2="{base_y + 4}" />')
        parts.append(f'<text class="tick-label" x="{x:.1f}" y="{base_y + 15}" text-anchor="middle">{tick}</text>')

    slot_h = plot_h / len(ordered)
    bar_h = min(18.0, slot_h * 0.30)

    for i, (label, row) in enumerate(ordered):
        cy = pad_t + (i + 0.5) * slot_h
        parts.append(f'<line class="tick" x1="{pad_l - 4}" x2="{pad_l}" y1="{cy:.1f}" y2="{cy:.1f}" />')
        parts.append(f'<text class="tick-label" x="{pad_l - 7}" y="{cy + 3.2:.1f}" text-anchor="end">{esc(label)}</text>')

        iss = row["issued_median_days"]
        y_iss = cy - bar_h - 1
        if iss > 0:
            w_iss = (iss / max_x) * plot_w
            parts.append(f'<rect x="{pad_l}" y="{y_iss:.1f}" width="{w_iss:.1f}" height="{bar_h:.1f}" fill="{C_BLUE}" />')
            parts.append(f'<text class="bar-label" x="{pad_l + w_iss + 5:.1f}" y="{y_iss + bar_h * 0.72:.1f}">{iss} d</text>')
        else:
            parts.append(f'<rect x="{pad_l}" y="{y_iss:.1f}" width="1.5" height="{bar_h:.1f}" fill="{C_BLUE}" />')
            parts.append(f'<text class="bar-label" x="{pad_l + 6:.1f}" y="{y_iss + bar_h * 0.72:.1f}">0 d</text>')

        cmp_days = row["completed_median_days"]
        y_cmp = cy + 1
        w_cmp = (cmp_days / max_x) * plot_w
        parts.append(f'<rect x="{pad_l}" y="{y_cmp:.1f}" width="{w_cmp:.1f}" height="{bar_h:.1f}" fill="{C_ORANGE}" />')
        parts.append(f'<text class="bar-label" x="{pad_l + w_cmp + 5:.1f}" y="{y_cmp + bar_h * 0.72:.1f}">{cmp_days} d</text>')

    parts.append(f'<rect class="spine" x="{pad_l}" y="{pad_t}" width="{plot_w}" height="{plot_h}" />')
    parts.append(
        f'<text class="axis-label" x="{pad_l + plot_w / 2:.1f}" y="{base_y + 34}" text-anchor="middle">'
        f'Median days from filing</text>'
    )

    parts.append(
        render_legend_box(
            pad_l + plot_w - 154,
            pad_t + 8,
            [
                {"color": C_BLUE, "label": "Filing to issued"},
                {"color": C_ORANGE, "label": "Filing to completed"},
            ],
            box_width=146,
        )
    )

    parts.append(
        f'<text class="note" x="{pad_l}" y="{height - 10}">'
        f'Median days across permits filed 2022–2026 (0 d = same-day approval; building p90 approval is 176–182 d).</text>'
    )

    return wrap_svg(
        width=SVG_WIDTH,
        height=height,
        title="Median Permit Turnaround Time (2022–2026)",
        aria_label=(
            "Grouped horizontal bar chart showing median filing-to-issued and filing-to-completed days "
            "for electrical and building permits"
        ),
        body="".join(parts),
    )


BUILDERS = {
    "solar-battery.svg": build_solar_battery,
    "heat-pumps.svg": build_heat_pumps,
    "neighborhoods.svg": build_neighborhoods,
    "stacking.svg": build_stacking,
    "turnaround.svg": build_turnaround,
}


def generate_all(chart_data, out_dir=DEFAULT_OUT_DIR):
    """Write all standalone SVG charts into out_dir and return the written paths."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    written = []
    for filename, builder in BUILDERS.items():
        svg = builder(chart_data)
        target = out_path / filename
        target.write_text(svg, encoding="utf-8")
        written.append(target)
    return written


def main():
    with open(DEFAULT_DATA_PATH, encoding="utf-8") as f:
        chart_data = json.load(f)
    written = generate_all(chart_data, DEFAULT_OUT_DIR)
    print(f"Generated {len(written)} SVG charts in {DEFAULT_OUT_DIR}/")


if __name__ == "__main__":
    main()
