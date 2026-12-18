"""Reproduce the frozen panel analysis and render paper figures without inference."""
import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import analyze_confirm as analysis
import pilot

LABELS = {
    "qwen3:14b-q4_K_M": "Qwen3 14B",
    "qwen3:8b-q4_K_M": "Qwen3 8B",
    "granite3.3:8b": "Granite 3.3 8B",
    "llama3.1:8b": "Llama 3.1 8B",
    "mistral:7b": "Mistral 7B",
}
PLOTS = [
    ("primary", "Cosmetic AI rename", "AI minus the mean of Partners and Group", 0.05),
    ("product", "Adding a profitable AI product", "Substantive AI rename minus cosmetic AI rename", None),
    ("pc", "Sensitivity to business information", "Product update minus baseline under the original name", None),
    ("pt_primary", "Price targets after a cosmetic AI rename", "AI minus the mean of Partners and Group", 0.5),
]


def verified_inputs(stage):
    companies = json.loads((ROOT / "data" / ("companies_dev.json" if stage == "devsmoke" else "companies_heldout.json")).read_text())
    if stage == "devsmoke":
        companies = companies[:8]
    jobs = pilot.build_jobs(companies)
    if stage == "heldout":
        pilot.clarify_product_updates(jobs)
    expected = {j["key"]: pilot.psha(j["prompt"]) for j in pilot.with_rr(jobs)}
    if len(expected) != (297 if stage == "devsmoke" else 5883):
        raise ValueError("Unexpected number of planned keys")
    paths = []
    for model in analysis.COUNTED:
        path = ROOT / ("out_" + stage) / (model.replace(":", "_") + ".jsonl")
        found = {}
        with path.open() as source:
            for line in source:
                row = json.loads(line)
                if row["model"] != model:
                    raise ValueError(f"Unexpected checkpoint in {path.name}")
                if not row.get("err"):
                    found[row["key"]] = row["psha"]
        if found != expected:
            raise ValueError(f"Incomplete or mismatched responses for {model}")
        paths.append(path)
    return paths, len(companies)


def render(summary, output, caption):
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"pdf.fonttype": 42, "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.spines.left": False})
    rows = []
    for key, title, subtitle, margin in PLOTS:
        fig, ax = plt.subplots(figsize=(8.3, 3.65))
        fig.subplots_adjust(left=.185, right=.665, top=.71, bottom=.29)
        fig.text(.025, .91, title, fontsize=15, weight="bold", color="#122d41")
        fig.text(.025, .83, subtitle, fontsize=10)
        fig.text(.70, .75, "Estimate [95% CI]       n", weight="bold", fontsize=8)
        ax.axvline(0, color="#41556b", lw=.9)
        if margin:
            ax.axvspan(-margin, margin, color="#e6edf2")
        ax.set_yticks(range(len(LABELS)), list(LABELS.values()))
        ax.set_ylim(4.6, -.6)
        ax.tick_params(axis="y", length=0, pad=8)
        ax.grid(axis="x", color="#dae0e6", linewidth=.55)
        ax.set_axisbelow(True)
        ax.set_xlabel("Percentage points" if key == "pt_primary" else "Recommendation points")
        for index, model in enumerate(LABELS):
            data = summary[model]
            result = data["secondary"][1][1] if key == "product" else data[key]
            valid = data["valid_PT" if key == "pt_primary" else "valid_E"]
            label = "Insufficient data"
            if result:
                mean, (low, high), (lo90, hi90), count = result
                color = "#00665e" if valid else "#637180"
                ax.plot([low, high], [index, index], color=color, lw=1.6)
                ax.plot(mean, index, "o" if valid else "s", color=color,
                        markerfacecolor=color if valid else "white", markersize=6)
                label = f"{mean:+.3f} [{low:+.3f}, {high:+.3f}]  {count}"
                rows.append([key, model, LABELS[model], valid, mean, low, high, lo90, hi90, count])
            ax.text(1.07, index, label, transform=ax.get_yaxis_transform(),
                    va="center", fontfamily="monospace", fontsize=8)
        note = "Filled circle = passes checks     Open square = descriptive only"
        if margin:
            note += f"     Shading = ±{margin} margin"
        fig.text(.025, .105, note, fontsize=8)
        fig.text(.025, .035, caption, fontsize=8, color="#445b6b")
        for extension in ("pdf", "png"):
            fig.savefig(output / f"{key}.{extension}", dpi=320)
        plt.close(fig)
    with (output / "estimates.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["contrast", "model", "label", "passes_checks", "mean", "low95", "high95", "low90", "high90", "companies"])
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["devsmoke", "heldout"])
    args = parser.parse_args()
    paths, n = verified_inputs(args.stage)
    final = args.stage == "heldout"
    report, summary = analysis.analyze(analysis.load(paths), args.stage, n, final=final)
    if final and report != (ROOT / "RESULTS_heldout.md").read_text():
        raise ValueError("Recomputed report differs from runner output")
    caption = "Held-out study  •  160 companies" if final else "Development check only  •  8 companies  •  Original product wording"
    output = ROOT / "paper" / ("panel_" + args.stage)
    render(summary, output, caption + "  •  5,000 company bootstrap resamples")
    (output / "analysis.md").write_text(report)


if __name__ == "__main__":
    main()
