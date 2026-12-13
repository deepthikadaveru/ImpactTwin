"""Render local, self-contained SVG diagnostics from the selection replay."""
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np


TARGETS = ("delay", "delay_variance", "drop_fraction")
LABELS = ("Mean delay · simulator time", "Delay variance · squared time", "Packet-loss fraction")
COLORS = ("#087565", "#a44832", "#544494", "#175180")


def text(x, y, label, size=12):
    return f'<text x="{x}" y="{y}" font-size="{size}">{escape(str(label))}</text>'


def line(x, y, xx, yy, color="#b2bbba"):
    return f'<path d="M {x:.2f} {y:.2f} L {xx:.2f} {yy:.2f}" stroke="{color}"/>'


def panel(title, x, y, x_bounds, y_bounds, xlabel, ylabel):
    xmin, xmax = x_bounds
    ymin, ymax = y_bounds
    def point(a, b):
        return x + 63 + 256 * (a - xmin) / max(xmax - xmin, 1e-12), y + 201 - 151 * (b - ymin) / max(ymax - ymin, 1e-12)
    pieces = [text(x + 10, y + 20, title, 14), text(x + 65, y + 42, ylabel), text(x + 90, y + 242, xlabel)]
    for frac in (0, .5, 1):
        a, b = xmin + (xmax - xmin) * frac, ymin + (ymax - ymin) * frac
        px, py = point(a, b)
        pieces.extend((line(x + 63, py, x + 319, py), text(x + 2, py + 3, f"{b:.3g}", 10),
                       text(px - 12, y + 221, f"{a:.3g}", 10)))
    return pieces, point


def render(result, values):
    width, height = 1120, 1170
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
           'aria-label="GNNet model selection diagnostics"><rect width="100%" height="100%" fill="#faf8f0"/>'
           '<g fill="#173e37" font-family="system-ui,sans-serif">',
           text(24, 30, "GNNet checkpoint selection diagnostics", 24),
           text(24, 53, "Development only · 48 scenarios · four matched completed tiers · both initialization seeds")]
    runs = result["runs"]
    colors = dict(zip(next(iter(runs.values()))["selection"], COLORS, strict=True))
    for col, (target, label) in enumerate(zip(TARGETS, LABELS, strict=True)):
        left = 25 + col * 360
        name = result["ranking"][target][0]["architecture"]
        valid = values["valid"][:, col]
        actual = values["labels"][valid, col]
        predicted = [values[f"{seed}:{name}"][valid, col] for seed in runs]
        high = max(float(actual.max()), *(float(p.max()) for p in predicted))
        pieces, point = panel(label, left, 82, (0, high), (0, high), "Observed", f"Predicted · {name}")
        pieces.append(line(*point(0, 0), *point(high, high), "#738580"))
        for p, color in zip(predicted, ("#087565", "#a44832")):
            for a, b in zip(actual, p, strict=True):
                x, y = point(a, b)
                pieces.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.55" fill="{color}" opacity=".35"/>')
        svg.extend(pieces)
        errors = np.concatenate([p - actual for p in predicted])
        counts, edges = np.histogram(errors, bins=37)
        pieces, point = panel("Residual distribution", left, 349, (edges[0], edges[-1]), (0, max(counts)),
                              "Predicted minus observed", "Paths across both seeds")
        for i, count in enumerate(counts):
            x, y = point(edges[i], count)
            xx, yy = point(edges[i + 1], 0)
            pieces.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{xx-x:.2f}" height="{yy-y:.2f}" fill="#087565"/>')
        svg.extend(pieces)
        series = [(seed, arch, [entry["mae"][target] for tier in run["history"][arch][:4] for entry in tier["curve"]])
                  for seed, run in runs.items() for arch in colors]
        upper = max(max(scores) for _, _, scores in series)
        pieces, point = panel("Learning curves", left, 616, (1, 16), (0, upper), "Completed epoch across tiers", "Core MAE")
        for seed, arch, scores in series:
            coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in (point(i + 1, s) for i, s in enumerate(scores)))
            dash = '' if seed.endswith("12") else ' stroke-dasharray="5 3"'
            pieces.append(f'<polyline points="{coords}" stroke="{colors[arch]}" fill="none" stroke-width="1.6"{dash}/>')
        svg.extend(pieces)
        ranks = result["ranking"][target]
        upper = max(row["mae_mean"] + row["mae_sample_sd"] for row in ranks)
        forest = result["baselines"]["forest"]["core"][target]["mae"]
        upper = max(upper, forest) * 1.06
        svg.extend((text(left + 10, 916, "Architecture comparison · core MAE", 14),
                    text(left + 10, 939, "Bars show the two-seed mean · line marks the forest")))
        for i, row in enumerate(ranks):
            a, y = left + 129, 968 + 34 * i
            length = 190 * row["mae_mean"] / upper
            svg.extend((text(left + 8, y, row["architecture"], 11),
                        f'<rect x="{a}" y="{y-11}" width="{length:.2f}" height="12" fill="{colors[row["architecture"]]}"/>',
                        text(a + 5, y + 15, f'{row["mae_mean"]:.5g} ± {row["mae_sample_sd"]:.3g}', 10)))
        x = left + 129 + 190 * forest / upper
        svg.append(line(x, 951, x, 1075, "#173e37"))
    svg.extend((text(30, 1123, "Scatter · green seed 20261212, coral seed 20261214. Curves · solid first seed, dashed second seed."),
                "</g></svg>"))
    return "\n".join(svg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = json.loads((args.directory / "selection-evaluation.json").read_text(encoding="utf-8"))
    with np.load(args.directory / "plot-values.npz", allow_pickle=False) as values:
        with (args.directory / "selection-diagnostics.svg").open("x", encoding="utf-8") as out:
            out.write(render(result, values))


if __name__ == "__main__":
    main()
