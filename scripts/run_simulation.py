"""Run the Monte Carlo study and draw its figures.

    python scripts/run_simulation.py                # writes outputs/simulation/*
    python scripts/run_simulation.py --reps 20000 --out docs/simulation
"""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reddcalc import plotting as P  # noqa: E402
from reddcalc.sampling import allocate, required_n  # noqa: E402
from reddcalc.simulate import DEFAULT_SCENARIO, simulate, summarise, sweep  # noqa: E402


def designs(scn):
    # A planner rarely knows the omission rates; the second Neyman design plans with
    # omission guessed at a quarter of its true value in the big strata.
    wrong = dict(scn.true_p)
    for h in ("forest", "nonforest"):
        wrong[h] = scn.true_p[h] / 4
    return {
        "Proportional": dict(method="proportional"),
        "Neyman, true rates": dict(method="neyman", expected_p=scn.true_p),
        "Neyman, omission guessed 4x too low": dict(method="neyman", expected_p=wrong),
        "100 points each in loss and buffer, rest proportional":
            dict(method="minimum", minimum={"loss": 100, "buffer": 100}),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=5000)
    ap.add_argument("--out", default="outputs/simulation")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    scn = DEFAULT_SCENARIO
    no_buffer = scn.merged("forest", "buffer", "Same district without a buffer stratum")
    ds = designs(scn)

    n_values = list(range(200, 4001, 100))
    table = sweep(scn, n_values, ds, args.reps, args.seed)
    nb = sweep(no_buffer, n_values,
               {"Neyman, true rates, no buffer stratum":
                dict(method="neyman", expected_p=no_buffer.true_p)}, args.reps, args.seed)
    table = pd.concat([table, nb], ignore_index=True)
    table.to_csv(out / "sweep.csv", index=False)

    planning = {
        "true_area_ha": scn.true_area, "map_area_ha": scn.map_area,
        "map_bias_pct": 100 * (scn.map_area - scn.true_area) / scn.true_area,
        "required_n_neyman": required_n(scn.stratum_areas, scn.true_p, "neyman"),
        "required_n_proportional": required_n(scn.stratum_areas, scn.true_p, "proportional"),
        "required_n_neyman_no_buffer": required_n(no_buffer.stratum_areas, no_buffer.true_p,
                                                  "neyman"),
        "scenario": {"strata_ha": scn.stratum_areas, "true_p": scn.true_p,
                     "notes": scn.notes},
        "reps": args.reps, "seed": args.seed,
    }

    # Figure 1: one design, the spread of estimates against truth and the map count.
    n1 = 1500
    n_h = allocate(scn.stratum_areas, n1, method="neyman", expected_p=scn.true_p)
    reps = simulate(scn, n_h, args.reps, args.seed)
    planning["figure1"] = {"n_total": n1, "n_h": n_h, **summarise(reps, scn.true_area)}
    (out / "summary.json").write_text(json.dumps(planning, indent=2), encoding="utf-8")

    P.style()
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.hist(reps.estimate / 1000, bins=60, color=P.SERIES[0], alpha=0.85,
            edgecolor="white", linewidth=0.5)
    ymax = ax.get_ylim()[1]
    for x, txt, c in [(scn.true_area / 1000, "True area", P.INK),
                      (scn.map_area / 1000, "Map pixel count", P.SERIES[1])]:
        ax.axvline(x, color=c, lw=1.6, ls="--" if c == P.INK else "-")
        ax.text(x, ymax * 0.97, f" {txt}\n {x:,.1f} k ha", color=P.INK, va="top", fontsize=9)
    ax.set_xlabel("Estimated deforested area, thousand ha (6-year reference period)")
    ax.set_ylabel("Simulated samples")
    ax.set_title(f"Sample estimates centre on the true area; the map count does not\n"
                 f"Simulated: illustrative district, n = {n1} points, Neyman allocation, "
                 f"{args.reps:,} samples")
    fig.savefig(out / "fig1_estimates_vs_map.png")
    plt.close(fig)

    # Figures 2 to 4: by sample size and design.
    order = list(ds) + ["Neyman, true rates, no buffer stratum"]
    colors = dict(zip(order, P.SERIES + ["#9c9c9c"]))
    styles = {order[-1]: ":"}
    specs = [
        ("share_within_10pct", 100, "Samples meeting the 10% rule (%)",
         "How often the 90% CI half-width stays within 10% of the estimate",
         "fig2_share_meeting_10pct.png"),
        ("ci90_coverage", 100, "Nominal 90% CIs that contain the true area (%)",
         "Coverage of the 90% confidence interval", "fig3_ci_coverage.png"),
        ("mean_inflation_pct", 1, "Average inflation of the area (%)",
         "Expected conservative inflation of a monitored deforestation area",
         "fig4_expected_inflation.png"),
    ]
    for col, k, ylab, title, fname in specs:
        fig, ax = plt.subplots(figsize=(7.2, 4.0))
        for i, d in enumerate(order):
            t = table[table.design == d]
            ax.plot(t.n_total, t[col] * k, color=colors[d], ls=styles.get(d, "-"),
                    lw=1.6 if d == order[-1] else 2, label=d)
        if col == "ci90_coverage":
            ax.axhline(90, color=P.REF, lw=1, ls="--")
            ax.text(4000, 90.6, "nominal 90%", ha="right", color=P.INK_2, fontsize=9)
        ax.set_xlabel("Total sample points")
        ax.set_ylabel(ylab)
        ax.set_title(f"{title}\nSimulated: illustrative district, {args.reps:,} samples "
                     "per point")
        ax.set_xlim(200, 4000)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=8.5)
        fig.savefig(out / fname)
        plt.close(fig)

    print(json.dumps({k: v for k, v in planning.items() if k != "scenario"}, indent=2))
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
