"""
build_charts.py

Generates five standalone, dark-mode-aware SVG charts from data/clean/chart_data.json
and saves them into charts/:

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
import textwrap

DEFAULT_DATA_PATH = Path("data/clean/chart_data.json")
DEFAULT_OUT_DIR = Path("charts")

SVG_WIDTH = 620

SVG_STYLE = """
.theme-chart {
  --c-card: var(--card, #ffffff);
  --c-text: var(--text, #1b1a18);
  --c-muted: var(--muted, #69645c);
  --c-line: var(--line, #e6e2da);
  --c-solar: var(--solar, #d99526);
  --c-battery: var(--battery, #3b82c4);
  --c-battery-deep: var(--battery-deep, #1d5594);
  --c-heat: var(--heat, #1f9d6b);
  --c-heat-deep: var(--heat-deep, #0d6e52);
  --c-heat-soft: var(--heat-soft, #76c7a1);
  --c-heat-muted: var(--heat-muted, #c7c4bc);
  --c-serif: var(--serif, "Newsreader", Georgia, serif);
  --c-sans: var(--sans, "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
  font-family: var(--c-sans);
  font-variant-numeric: tabular-nums;
}
@media (prefers-color-scheme: dark) {
  .theme-chart {
    --c-card: var(--card, #24221f);
    --c-text: var(--text, #f0ede7);
    --c-muted: var(--muted, #a19a90);
    --c-line: var(--line, #36332e);
    --c-solar: var(--solar, #ebb144);
    --c-battery: var(--battery, #60a5e8);
    --c-battery-deep: var(--battery-deep, #3b82d6);
    --c-heat: var(--heat, #4cc38a);
    --c-heat-deep: var(--heat-deep, #1e8260);
    --c-heat-soft: var(--heat-soft, #93e2ba);
    --c-heat-muted: var(--heat-muted, #58544d);
  }
}
.chart-title { font-family: var(--c-serif); font-size: 19px; font-weight: 500; fill: var(--c-text); letter-spacing: -0.01em; }
.chart-sub { font-size: 13px; fill: var(--c-muted); }
.axis-base { stroke: var(--c-line); stroke-width: 1.2; }
.axis-grid { stroke: var(--c-line); stroke-width: 0.8; stroke-dasharray: 2 3; }
.axis-label { font-size: 11.5px; fill: var(--c-muted); }
.axis-title { font-size: 11.5px; fill: var(--c-muted); }
.stack-head { font-size: 12.5px; font-weight: 600; fill: var(--c-text); }
.stack-val { font-weight: 600; fill: var(--c-text); }
.bar-val { font-size: 11.5px; font-weight: 600; fill: var(--c-text); paint-order: stroke; stroke: var(--c-card); stroke-width: 3px; stroke-linejoin: round; }
.bar-val.battery-val { fill: var(--c-battery); }
.anno-line { stroke: var(--c-muted); stroke-width: 1.1; stroke-dasharray: 4 3; opacity: 0.8; }
.anno-text { font-size: 11.5px; font-weight: 500; fill: var(--c-text); paint-order: stroke; stroke: var(--c-card); stroke-width: 3px; stroke-linejoin: round; }
.anno-sub { font-size: 11px; fill: var(--c-muted); paint-order: stroke; stroke: var(--c-card); stroke-width: 3px; stroke-linejoin: round; }
.scatter-dot { fill: var(--c-heat); stroke: var(--c-card); stroke-width: 1.4; }
.scatter-dot.muted { fill: var(--c-muted); opacity: 0.48; stroke: none; }
.scatter-label { font-size: 11.5px; font-weight: 500; fill: var(--c-text); paint-order: stroke; stroke: var(--c-card); stroke-width: 3.5px; stroke-linejoin: round; }
.leader-line { stroke: var(--c-muted); stroke-width: 1; opacity: 0.75; }
.track-label { font-size: 12px; font-weight: 500; fill: var(--c-text); }
.range-line { stroke-width: 2.2; stroke-linecap: round; opacity: 0.55; }
.range-line.issued { stroke: var(--c-battery); }
.range-line.comp { stroke: var(--c-heat); }
.range-cap { stroke-width: 1.8; }
.range-cap.issued { stroke: var(--c-battery); }
.range-cap.comp { stroke: var(--c-heat); }
.range-dot.issued { fill: var(--c-battery); }
.range-dot.comp { fill: var(--c-heat); }
.range-text { font-size: 11px; fill: var(--c-muted); paint-order: stroke; stroke: var(--c-card); stroke-width: 3px; stroke-linejoin: round; }
.legend-text { font-size: 12.5px; fill: var(--c-muted); }
.legend-val { font-weight: 600; fill: var(--c-text); }
.chart-note { font-size: 12px; fill: var(--c-muted); }
""".strip()


def esc(value):
    return escape(str(value), quote=True)


def fmt(value):
    return f"{int(value):,}"


def hatch_pattern(pattern_id):
    return (
        f'<pattern id="{esc(pattern_id)}" width="6" height="6" '
        f'patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">'
        f'<line x1="0" y1="0" x2="0" y2="6" stroke="var(--c-card)" '
        f'stroke-width="2.2" stroke-opacity="0.55" />'
        f'</pattern>'
    )


def render_legend(items, start_y, x_start=20):
    """Render an inline SVG legend row with fixed horizontal spacing."""
    parts = []
    x = x_start
    for item in items:
        label = item["label"]
        value = item.get("value")
        parts.append(
            f'<rect x="{x}" y="{start_y - 9}" width="9" height="9" rx="2" fill="{item["color"]}" />'
        )
        if value:
            parts.append(
                f'<text class="legend-text" x="{x + 14}" y="{start_y}">'
                f'{esc(label)} <tspan class="legend-val">{esc(value)}</tspan></text>'
            )
            text_chars = len(label) + 1 + len(value)
        else:
            parts.append(
                f'<text class="legend-text" x="{x + 14}" y="{start_y}">{esc(label)}</text>'
            )
            text_chars = len(label)
        x += 14 + round(text_chars * 6.8) + 22
    return "".join(parts)


def render_note(text, start_y, width=82, x=20):
    """Wrap footnote prose into SVG <text> lines and return (svg_str, next_y)."""
    lines = textwrap.wrap(text, width=width)
    tspans = []
    for idx, line in enumerate(lines):
        dy = "0" if idx == 0 else "17"
        tspans.append(f'<tspan x="{x}" dy="{dy}">{esc(line)}</tspan>')
    svg = f'<text class="chart-note" x="{x}" y="{start_y}">{"".join(tspans)}</text>'
    return svg, start_y + max(0, len(lines) - 1) * 17


def wrap_svg(title, subtitle, aria_label, height, body, defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="theme-chart" '
        f'viewBox="0 0 {SVG_WIDTH} {height}" role="img" aria-label="{esc(aria_label)}">\n'
        f'  <title>{esc(title)}</title>\n'
        f'  <defs>\n'
        f'    <style>{SVG_STYLE}</style>\n'
        f'    {defs}\n'
        f'  </defs>\n'
        f'  <rect x="0.5" y="0.5" width="{SVG_WIDTH - 1}" height="{height - 1}" rx="16" '
        f'fill="var(--c-card)" stroke="var(--c-line)" />\n'
        f'  <text class="chart-title" x="20" y="36">{esc(title)}</text>\n'
        f'  <text class="chart-sub" x="20" y="56">{esc(subtitle)}</text>\n'
        f'  {body}\n'
        f'</svg>\n'
    )


def build_solar_battery(data):
    rows = [r for r in data["annual"] if r["year"] >= 2015]
    pad_l, pad_r, pad_t = 54, 24, 98
    plot_w = SVG_WIDTH - pad_l - pad_r
    plot_h = 186
    base_y = pad_t + plot_h
    max_y = 1100
    slot_w = plot_w / len(rows)
    bar_w = min(28, slot_w * 0.65)

    def y_pos(v):
        return pad_t + plot_h - (v / max_y) * plot_h

    parts = []
    for tick in (0, 300, 600, 900):
        y = y_pos(tick)
        cls = "axis-base" if tick == 0 else "axis-grid"
        parts.append(f'<line class="{cls}" x1="{pad_l}" x2="{SVG_WIDTH - pad_r}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<text class="axis-label" x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end">{fmt(tick)}</text>')

    idx_2023 = next((i for i, r in enumerate(rows) if r["year"] == 2023), -1)
    if idx_2023 >= 0:
        x_nem = pad_l + idx_2023 * slot_w + slot_w * 0.14
        parts.append(f'<line class="anno-line" x1="{x_nem:.1f}" x2="{x_nem:.1f}" y1="{pad_t - 6}" y2="{base_y}" />')
        parts.append(f'<text class="anno-text" x="{x_nem - 6:.1f}" y="{pad_t - 10}" text-anchor="end">NEM 3.0 (Apr 2023) →</text>')

    for i, r in enumerate(rows):
        cx = pad_l + (i + 0.5) * slot_w
        x = cx - bar_w / 2
        acc = 0
        for val, fill in (
            (r["solar_only"], "var(--c-solar)"),
            (r["solar_battery"], "var(--c-battery)"),
            (r["battery_standalone"], "var(--c-battery-deep)"),
        ):
            if not val:
                continue
            y_top = y_pos(acc + val)
            y_bot = y_pos(acc)
            h = max(1.0, y_bot - y_top)
            parts.append(
                f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
                f'fill="{fill}" stroke="var(--c-card)" stroke-width="0.6" rx="1" />'
            )
            acc += val

        if r["incomplete"]:
            y_top = y_pos(acc)
            h = y_pos(0) - y_top
            parts.append(
                f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
                f'fill="url(#hatch-solar-2026)" rx="1" />'
            )

        if r["year"] >= 2023:
            pct_label = f'{round(r["solar_battery_pct"])}%{"*" if r["incomplete"] else ""}'
            parts.append(
                f'<text class="bar-val battery-val" x="{cx:.1f}" y="{y_pos(acc) - 6:.1f}" '
                f'text-anchor="middle">{pct_label}</text>'
            )

        yr_label = f'{r["year"]}*' if r["incomplete"] else str(r["year"])
        parts.append(f'<text class="axis-label" x="{cx:.1f}" y="{base_y + 18}" text-anchor="middle">{yr_label}</text>')

    idx_2025 = next((i for i, r in enumerate(rows) if r["year"] == 2025), -1)
    if idx_2025 >= 0:
        r25 = rows[idx_2025]
        cx25 = pad_l + (idx_2025 + 0.5) * slot_w
        tot25 = r25["solar_total"] + r25["battery_standalone"]
        parts.append(
            f'<text class="anno-sub" x="{cx25:.1f}" y="{y_pos(tot25) - 20:.1f}" '
            f'text-anchor="middle">Share w/ battery</text>'
        )

    legend_y = base_y + 44
    parts.append(render_legend([
        {"color": "var(--c-solar)", "label": "Solar only"},
        {"color": "var(--c-battery)", "label": "Solar + battery"},
        {"color": "var(--c-battery-deep)", "label": "Standalone battery"},
    ], legend_y))

    note_svg, note_end_y = render_note(
        '*2026 is partial through Dec 9: online EW electrical permits stopped Aug 28 '
        '(while SolarAPP+ permits kept arriving), and pending "filed" permits are excluded. '
        'Median parsed solar size grew from 4.6 kW in 2022–2023 to 6.0 kW in 2025.',
        legend_y + 24,
    )
    parts.append(note_svg)
    height = note_end_y + 22

    return wrap_svg(
        title="Residential solar & battery permits by year",
        subtitle="Issued or completed San Francisco permits, 2015–2026",
        aria_label=(
            "Stacked bar chart of residential solar and battery permits from 2015 to 2026 "
            "showing battery attachment jumping from 13% in 2023 to 79% in 2025 and 2026"
        ),
        height=height,
        body="".join(parts),
        defs=hatch_pattern("hatch-solar-2026"),
    )


def build_heat_pumps(data):
    rows = [r for r in data["annual"] if r["year"] >= 2015]
    pad_l, pad_r, pad_t = 50, 24, 96
    plot_w = SVG_WIDTH - pad_l - pad_r
    plot_h = 186
    base_y = pad_t + plot_h
    max_y = 360
    slot_w = plot_w / len(rows)
    bar_w = min(28, slot_w * 0.65)

    def y_pos(v):
        return pad_t + plot_h - (v / max_y) * plot_h

    parts = []
    for tick in (0, 100, 200, 300):
        y = y_pos(tick)
        cls = "axis-base" if tick == 0 else "axis-grid"
        parts.append(f'<line class="{cls}" x1="{pad_l}" x2="{SVG_WIDTH - pad_r}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<text class="axis-label" x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end">{fmt(tick)}</text>')

    for i, r in enumerate(rows):
        cx = pad_l + (i + 0.5) * slot_w
        x = cx - bar_w / 2
        acc = 0
        for val, fill in (
            (r["hp_hvac"], "var(--c-heat)"),
            (r["hp_water_heater"], "var(--c-heat-deep)"),
            (r["hp_both"], "var(--c-heat-soft)"),
            (r["hp_unspecified"], "var(--c-heat-muted)"),
        ):
            if not val:
                continue
            y_top = y_pos(acc + val)
            y_bot = y_pos(acc)
            h = max(1.0, y_bot - y_top)
            parts.append(
                f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
                f'fill="{fill}" stroke="var(--c-card)" stroke-width="0.6" rx="1" />'
            )
            acc += val

        if r["incomplete"]:
            y_top = y_pos(acc)
            h = y_pos(0) - y_top
            parts.append(
                f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
                f'fill="url(#hatch-hp-2026)" rx="1" />'
            )

        if r["year"] >= 2020:
            label = f'{r["hp_total"]}*' if r["incomplete"] else str(r["hp_total"])
            parts.append(
                f'<text class="bar-val" x="{cx:.1f}" y="{y_pos(acc) - 6:.1f}" text-anchor="middle">{label}</text>'
            )

        yr_label = f'{r["year"]}*' if r["incomplete"] else str(r["year"])
        parts.append(f'<text class="axis-label" x="{cx:.1f}" y="{base_y + 18}" text-anchor="middle">{yr_label}</text>')

    ytd25 = next(y for y in data["ytd_jan_aug"] if y["year"] == 2025)
    ytd26 = next(y for y in data["ytd_jan_aug"] if y["year"] == 2026)
    parts.append(
        f'<text class="anno-text" x="{pad_l + 8}" y="{pad_t + 14}">'
        f'Jan–Aug pace: {ytd26["hp_jan_aug"]} in 2026 vs. {ytd25["hp_jan_aug"]} in 2025</text>'
    )
    parts.append(
        f'<text class="anno-sub" x="{pad_l + 8}" y="{pad_t + 29}">'
        f'Online EW electrical permits stopped after Sept 8, 2026</text>'
    )

    legend_y = base_y + 44
    parts.append(render_legend([
        {"color": "var(--c-heat)", "label": "Space HVAC"},
        {"color": "var(--c-heat-deep)", "label": "Water heater"},
        {"color": "var(--c-heat-soft)", "label": "HVAC & water"},
        {"color": "var(--c-heat-muted)", "label": "Not specified"},
    ], legend_y))

    note_svg, note_end_y = render_note(
        "*2026 is partial: EW electrical permits (68% of prior heat pump volume) ended Sept 8, "
        "and standalone Plumbing/Mechanical (PM/PMW) permits are not in this export.",
        legend_y + 24,
    )
    parts.append(note_svg)
    height = note_end_y + 22

    return wrap_svg(
        title="Residential heat pump permits by equipment type",
        subtitle="Issued or completed San Francisco permits, 2015–2026",
        aria_label=(
            "Stacked bar chart of residential heat pump permits from 2015 to 2026 "
            "broken down into space HVAC, water heating, both, and unspecified"
        ),
        height=height,
        body="".join(parts),
        defs=hatch_pattern("hatch-hp-2026"),
    )


def build_neighborhoods(data):
    nbs = data["neighborhoods"]
    pad_l, pad_r, pad_t = 56, 26, 84
    plot_w = SVG_WIDTH - pad_l - pad_r
    plot_h = 250
    base_y = pad_t + plot_h
    max_x, max_y = 1800, 120

    def x_pos(v):
        return pad_l + (v / max_x) * plot_w

    def y_pos(v):
        return pad_t + plot_h - (v / max_y) * plot_h

    parts = []
    for ty in (0, 30, 60, 90, 120):
        y = y_pos(ty)
        cls = "axis-base" if ty == 0 else "axis-grid"
        parts.append(f'<line class="{cls}" x1="{pad_l}" x2="{SVG_WIDTH - pad_r}" y1="{y:.1f}" y2="{y:.1f}" />')
        parts.append(f'<text class="axis-label" x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end">{ty}</text>')

    for tx in (0, 400, 800, 1200, 1600):
        x = x_pos(tx)
        if tx > 0:
            parts.append(f'<line class="axis-grid" x1="{x:.1f}" x2="{x:.1f}" y1="{pad_t}" y2="{base_y}" />')
        parts.append(f'<text class="axis-label" x="{x:.1f}" y="{base_y + 17}" text-anchor="middle">{fmt(tx)}</text>')

    parts.append(
        f'<text class="axis-title" x="{(pad_l + SVG_WIDTH - pad_r) / 2:.1f}" y="{base_y + 34}" '
        f'text-anchor="middle">Solar PV permits (2003–2026)</text>'
    )
    mid_y = pad_t + plot_h / 2
    parts.append(
        f'<text class="axis-title" x="20" y="{mid_y:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 20 {mid_y:.1f})">Heat pump permits</text>'
    )

    total_sol = sum(d["solar"] for d in nbs)
    total_hp = sum(d["heat_pump"] for d in nbs)
    ratio = total_hp / total_sol
    ref_max_solar = min(max_x, max_y / ratio)
    parts.append(
        f'<line class="anno-line" x1="{x_pos(0):.1f}" y1="{y_pos(0):.1f}" '
        f'x2="{x_pos(ref_max_solar):.1f}" y2="{y_pos(ref_max_solar * ratio):.1f}" />'
    )
    parts.append(
        f'<text class="anno-sub" x="{x_pos(ref_max_solar) - 6:.1f}" y="{y_pos(ref_max_solar * ratio) + 12:.1f}" '
        f'text-anchor="end">Citywide avg (~9 HP per 100 solar)</text>'
    )

    labels = {
        "West of Twin Peaks": (-8, 4, "end", "West of Twin Peaks", False),
        "Sunset/Parkside": (-8, 13, "end", "Sunset/Parkside", False),
        "Bernal Heights": (8, -4, "start", "Bernal Heights", False),
        "Noe Valley": (8, 8, "start", "Noe Valley", False),
        "Mission": (-8, 4, "end", "Mission", False),
        "Castro/Upper Market": (-8, 4, "end", "Castro/Upper Market", False),
        "Inner Sunset": (8, -3, "start", "Inner Sunset", False),
        "Outer Richmond": (8, 9, "start", "Outer Richmond", False),
        "Bayview Hunters Point": (8, 4, "start", "Bayview", False),
        "Excelsior": (-8, -5, "end", "Excelsior", False),
        "Oceanview/Merced/Ingleside": (8, 6, "start", "Oceanview (OMI)", False),
        "Potrero Hill": (-8, 2, "end", "Potrero Hill", False),
        "Glen Park": (-8, 7, "end", "Glen Park", False),
        "Financial District/South Beach": (6, -30, "start", "FiDi / South Beach*", True),
    }

    for nb in nbs:
        if nb["name"] in labels:
            continue
        parts.append(
            f'<circle class="scatter-dot muted" cx="{x_pos(nb["solar"]):.1f}" cy="{y_pos(nb["heat_pump"]):.1f}" r="3.2" />'
        )

    for nb in nbs:
        cfg = labels.get(nb["name"])
        if not cfg:
            continue
        dx, dy, anchor, text, leader = cfg
        cx = x_pos(nb["solar"])
        cy = y_pos(nb["heat_pump"])
        if leader:
            parts.append(
                f'<line class="leader-line" x1="{cx:.1f}" y1="{cy - 4:.1f}" '
                f'x2="{cx + 4:.1f}" y2="{cy + dy + 3:.1f}" />'
            )
        parts.append(f'<circle class="scatter-dot" cx="{cx:.1f}" cy="{cy:.1f}" r="4.2" />')
        parts.append(
            f'<text class="scatter-label" x="{cx + dx:.1f}" y="{cy + dy:.1f}" '
            f'text-anchor="{anchor}">{esc(text)}</text>'
        )

    note_svg, note_end_y = render_note(
        "Raw permit counts are not yet normalized by neighborhood housing units. "
        "*Financial District/South Beach heat pump permits include some large residential/mixed-use "
        "towers and remaining commercial electrical filings lacking parcel building-use metadata.",
        base_y + 58,
    )
    parts.append(note_svg)
    height = note_end_y + 22

    return wrap_svg(
        title="Solar vs. heat pump permits by neighborhood",
        subtitle="Raw cumulative residential permits (2003–2026); each dot is one neighborhood",
        aria_label=(
            "Scatter plot comparing solar PV permits against heat pump permits across San Francisco "
            "neighborhoods, showing Mission, Castro, Noe Valley, and Bernal Heights ahead on heat pumps "
            "while Bayview and Excelsior rank much higher on solar"
        ),
        height=height,
        body="".join(parts),
    )


def build_stacking(data):
    s = data["stacking"]
    pad_l, pad_r = 20, 20
    bar_w = SVG_WIDTH - pad_l - pad_r
    bar_h = 16

    hp_only = s["hp_addresses"] - s["both_addresses"]
    both_pct = s["hp_with_solar_pct"]
    hp_only_pct = round(100 - both_pct, 1)

    w_both = (s["both_addresses"] / s["hp_addresses"]) * bar_w
    w_hp_only = bar_w - w_both

    w_sol_first = (s["solar_first"] / s["both_addresses"]) * bar_w
    w_same = (s["same_year"] / s["both_addresses"]) * bar_w
    w_hp_first = bar_w - w_sol_first - w_same

    p_sol_first = round((100 * s["solar_first"]) / s["both_addresses"])
    p_same = round((100 * s["same_year"]) / s["both_addresses"])
    p_hp_first = 100 - p_sol_first - p_same

    y1 = 92
    y2 = 160

    parts = [
        f'<text class="stack-head" x="{pad_l}" y="{y1 - 9}">All {fmt(s["hp_addresses"])} heat pump addresses</text>',
        f'<rect x="{pad_l}" y="{y1}" width="{w_both:.1f}" height="{bar_h}" fill="var(--c-solar)" rx="4" />',
        f'<rect x="{pad_l + w_both + 2:.1f}" y="{y1}" width="{w_hp_only - 2:.1f}" height="{bar_h}" fill="var(--c-heat)" rx="4" />',
        f'<text class="axis-label" x="{pad_l}" y="{y1 + bar_h + 17}">Solar + heat pump: '
        f'<tspan class="stack-val">{fmt(s["both_addresses"])}</tspan> ({both_pct}%)</text>',
        f'<text class="axis-label" x="{SVG_WIDTH - pad_r}" y="{y1 + bar_h + 17}" text-anchor="end">'
        f'Heat pump only: <tspan class="stack-val">{fmt(hp_only)}</tspan> ({hp_only_pct}%)</text>',
        f'<text class="stack-head" x="{pad_l}" y="{y2 - 10}">Sequence among the {fmt(s["both_addresses"])} homes with both</text>',
        f'<rect x="{pad_l}" y="{y2}" width="{w_sol_first - 1:.1f}" height="{bar_h}" fill="var(--c-solar)" rx="4" />',
        f'<rect x="{pad_l + w_sol_first + 1:.1f}" y="{y2}" width="{w_same - 2:.1f}" height="{bar_h}" fill="var(--c-battery)" rx="4" />',
        f'<rect x="{pad_l + w_sol_first + w_same + 1:.1f}" y="{y2}" width="{w_hp_first - 1:.1f}" height="{bar_h}" fill="var(--c-heat)" rx="4" />',
    ]

    legend_y = y2 + bar_h + 26
    parts.append(render_legend([
        {"color": "var(--c-solar)", "label": "Solar first", "value": f'{s["solar_first"]} ({p_sol_first}%)'},
        {"color": "var(--c-battery)", "label": "Same year", "value": f'{s["same_year"]} ({p_same}%)'},
        {"color": "var(--c-heat)", "label": "Heat pump first", "value": f'{s["hp_first"]} ({p_hp_first}%)'},
    ], legend_y))

    height = legend_y + 20
    return wrap_svg(
        title="Electrification stacking at the same address",
        subtitle=f"{both_pct}% of residential heat pump addresses also pulled a solar PV permit",
        aria_label="Proportion bars showing 27.7% of heat pump addresses also have solar, with 63% adding solar first",
        height=height,
        body="".join(parts),
    )


def build_turnaround(data):
    rows = data["turnaround"]
    pad_l, pad_r, pad_t = 208, 28, 80
    plot_w = SVG_WIDTH - pad_l - pad_r
    row_h = 52
    plot_h = row_h * len(rows)
    base_y = pad_t + plot_h
    max_days = 600

    def x_pos(d):
        return pad_l + (d / max_days) * plot_w

    parts = []
    for d, label in ((0, "0d"), (180, "180d (6 mo)"), (365, "365d (1 yr)"), (540, "540d")):
        x = x_pos(d)
        cls = "axis-base" if d == 0 else ("anno-line" if d == 365 else "axis-grid")
        anchor = "start" if d == 0 else "middle"
        parts.append(f'<line class="{cls}" x1="{x:.1f}" x2="{x:.1f}" y1="{pad_t - 4}" y2="{base_y}" />')
        parts.append(f'<text class="axis-label" x="{x:.1f}" y="{base_y + 16}" text-anchor="{anchor}">{label}</text>')

    parts.append(
        f'<text class="axis-title" x="{pad_l + plot_w / 2:.1f}" y="{base_y + 34}" text-anchor="middle">'
        f'Calendar days from filing (dot = median, end tick = 90th percentile)</text>'
    )

    for i, r in enumerate(rows):
        y_top = pad_t + i * row_h
        y_iss = y_top + 17
        y_cmp = y_top + 34

        if i > 0:
            parts.append(f'<line class="axis-grid" x1="20" x2="{SVG_WIDTH - pad_r}" y1="{y_top:.1f}" y2="{y_top:.1f}" />')

        split = r["label"].split(" (")
        main_label = split[0]
        sub_text = f'({split[1].replace(")", "")}, n={fmt(r["count"])})' if len(split) > 1 else f'(n={fmt(r["count"])})'

        parts.append(f'<text class="track-label" x="{pad_l - 12}" y="{y_iss + 2:.1f}" text-anchor="end">{esc(main_label)}</text>')
        parts.append(f'<text class="anno-sub" x="{pad_l - 12}" y="{y_cmp + 1:.1f}" text-anchor="end">{esc(sub_text)}</text>')

        x_iss_med = x_pos(r["issued_median_days"])
        x_iss_p90 = x_pos(r["issued_p90_days"])
        parts.append(f'<line class="range-line issued" x1="{x_pos(0):.1f}" x2="{x_iss_p90:.1f}" y1="{y_iss:.1f}" y2="{y_iss:.1f}" />')
        if r["issued_p90_days"] > r["issued_median_days"]:
            parts.append(f'<line class="range-cap issued" x1="{x_iss_p90:.1f}" x2="{x_iss_p90:.1f}" y1="{y_iss - 4:.1f}" y2="{y_iss + 4:.1f}" />')
        parts.append(f'<circle class="range-dot issued" cx="{x_iss_med:.1f}" cy="{y_iss:.1f}" r="4.2" />')
        iss_txt = (
            "0d instant"
            if r["issued_p90_days"] == 0
            else f'{r["issued_median_days"]}d med · {r["issued_p90_days"]}d p90'
        )
        parts.append(f'<text class="range-text" x="{x_iss_p90 + 7:.1f}" y="{y_iss + 4:.1f}">{iss_txt}</text>')

        x_cmp_med = x_pos(r["completed_median_days"])
        x_cmp_p90 = x_pos(r["completed_p90_days"])
        parts.append(f'<line class="range-line comp" x1="{x_pos(0):.1f}" x2="{x_cmp_p90:.1f}" y1="{y_cmp:.1f}" y2="{y_cmp:.1f}" />')
        parts.append(f'<line class="range-cap comp" x1="{x_cmp_p90:.1f}" x2="{x_cmp_p90:.1f}" y1="{y_cmp - 4:.1f}" y2="{y_cmp + 4:.1f}" />')
        parts.append(f'<circle class="range-dot comp" cx="{x_cmp_med:.1f}" cy="{y_cmp:.1f}" r="4.2" />')
        cmp_anchor = "end" if r["completed_p90_days"] > 470 else "start"
        cmp_x = x_cmp_p90 - 4 if r["completed_p90_days"] > 470 else x_cmp_p90 + 7
        cmp_y = y_cmp - 6 if r["completed_p90_days"] > 470 else y_cmp + 4
        parts.append(
            f'<text class="range-text" x="{cmp_x:.1f}" y="{cmp_y:.1f}" text-anchor="{cmp_anchor}">'
            f'{r["completed_median_days"]}d med · {r["completed_p90_days"]}d p90</text>'
        )

    legend_y = base_y + 58
    parts.append(render_legend([
        {"color": "var(--c-battery)", "label": "Filed → Issued"},
        {"color": "var(--c-heat)", "label": "Filed → Completed"},
    ], legend_y))

    height = legend_y + 20
    return wrap_svg(
        title="Permit turnaround times by filing track (2022–2026)",
        subtitle="Calendar days from filing to issuance and final completion",
        aria_label=(
            "Horizontal range chart showing instant 0-day issuance for electrical permits versus "
            "16 to 42 median days and up to 182 days at the 90th percentile for building permits"
        ),
        height=height,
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
