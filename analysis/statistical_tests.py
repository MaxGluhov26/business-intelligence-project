"""Confirmatory statistical tests behind the BI findings.

Re-implements in Python the three tests that were first run in Excel's Analysis ToolPak,
with the corrections made after review:
  1. Multiple regression: production volume vs. machine hours, energy and capacity.
     Read as association, not causation; reported with heteroskedasticity-robust (HC3)
     standard errors, standardised coefficients and variance inflation factors.
  2. Transport cost ratio across transport modes (Meat): the group sizes are very
     unequal (Refrigerated Truck dominates) and the variances differ by orders of
     magnitude, so Welch's ANOVA and the Kruskal-Wallis test are reported next to the
     classic one-way ANOVA.
  3. Capacity utilisation vs. waste rate (Dairy, producer-year level): Pearson and
     Spearman correlation.

Run:  python analysis/statistical_tests.py   (after etl/build_warehouse.py)
Writes analysis/results.md
"""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.oneway import anova_oneway
from statsmodels.stats.outliers_influence import variance_inflation_factor

ROOT = Path(__file__).resolve().parents[1]
WH = ROOT / "data" / "warehouse"
ALPHA = 0.05


def load():
    read = lambda n: pd.read_csv(WH / f"{n}.csv")
    return read("FactProduction"), read("FactTransfer"), read("DimProducer"), read("DimProduct")


def regression(prod: pd.DataFrame, producers: pd.DataFrame) -> list[str]:
    runs = (
        prod.groupby(["ProductionID", "ProducerID"], as_index=False)
        .agg(QuantityKg=("QuantityKg", "sum"), MachineHours=("MachineHours", "sum"), EnergyKWh=("EnergyKWh", "sum"))
        .merge(producers[["ProducerID", "CapacityKgPerYear"]], on="ProducerID")
        .dropna(subset=["CapacityKgPerYear"])
    )
    xcols = ["MachineHours", "EnergyKWh", "CapacityKgPerYear"]
    X = sm.add_constant(runs[xcols])
    y = runs.QuantityKg
    ols = sm.OLS(y, X).fit()
    robust = ols.get_robustcov_results(cov_type="HC3")
    z = (runs[xcols] - runs[xcols].mean()) / runs[xcols].std()
    betas = sm.OLS((y - y.mean()) / y.std(), z).fit().params
    vif = [variance_inflation_factor(X.values, i) for i in range(1, X.shape[1])]

    lines = [
        "## 1. What is production volume associated with?",
        "",
        "**Question.** Are machine hours, energy use and producer capacity associated with the quantity",
        "produced in a production run? (Regression shows association only, not that these inputs *cause* output.)",
        "",
        f"**Data.** {len(runs):,} production runs from producers with a reported capacity.",
        "",
        f"**Model fit.** R² = {ols.rsquared:.3f}, adjusted R² = {ols.rsquared_adj:.3f}, "
        f"F = {ols.fvalue:.1f}, p {fmt_p(ols.f_pvalue)}.",
        "",
        "| Predictor | Coefficient | Robust SE (HC3) | p (HC3) | Standardised β | VIF |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for i, c in enumerate(xcols, start=1):
        lines.append(
            f"| {c} | {robust.params[i]:.4f} | {robust.bse[i]:.4f} | {fmt_p(robust.pvalues[i], eq=False)} | "
            f"{betas[c]:.3f} | {vif[i - 1]:.2f} |"
        )
    sig = [c for i, c in enumerate(xcols, start=1) if robust.pvalues[i] < ALPHA]
    lines += [
        "",
        f"**Reading.** The model explains about {ols.rsquared:.0%} of the variation in run size. "
        f"Predictors significant at α = {ALPHA} with robust errors: {', '.join(sig) or 'none'}. "
        "VIF values near 1 mean the predictors are not redundant. "
        "Larger runs tend to come from higher-capacity producers and use more energy; "
        "this supports looking at several resources together when planning extra local output, "
        "but it does not show that adding one resource alone would raise output.",
        "",
    ]
    return lines


def transport_modes(tr: pd.DataFrame, products: pd.DataFrame) -> list[str]:
    t = tr.merge(products[["ProductID", "ProductCategory"]], on="ProductID")
    t = t[(t.ProductCategory == "Meat") & (t.TransferStatus == "Delivered") & (t.TransferType != "Waste Disposal")]
    ship = t.groupby(["TransferID", "TransportMode"], as_index=False)[["TransportCostILS", "TransferredValueILS"]].sum()
    ship["CostRatio"] = ship.TransportCostILS / ship.TransferredValueILS
    groups = {m: g.CostRatio.values for m, g in ship.groupby("TransportMode")}

    plot_modes(groups)
    classic = stats.f_oneway(*groups.values())
    welch = anova_oneway(list(groups.values()), use_var="unequal")
    kw = stats.kruskal(*groups.values())
    modes = sorted(groups)
    pairs = [(a, b) for i, a in enumerate(modes) for b in modes[i + 1:]]
    raw_p = [stats.mannwhitneyu(groups[a], groups[b]).pvalue for a, b in pairs]
    holm = multipletests(raw_p, method="holm")[1]

    lines = [
        "## 2. Does the transport cost ratio differ by transport mode? (Meat)",
        "",
        "**Question.** For delivered meat supply shipments, is transport cost as a share of the goods' value different",
        "between transport modes?",
        "",
        "| Mode | Shipments | Median ratio | Mean ratio | Std dev |",
        "|---|---:|---:|---:|---:|",
    ]
    for m, v in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"| {m} | {len(v)} | {np.median(v):.3f} | {v.mean():.3f} | {v.std(ddof=1):.3f} |")
    lines += [
        "",
        "| Test | Statistic | p |",
        "|---|---:|---:|",
        f"| One-way ANOVA (equal variances assumed) | F = {classic.statistic:.3f} | {fmt_p(classic.pvalue, eq=False)} |",
        f"| Welch's ANOVA (unequal variances) | F = {welch.statistic:.3f} | {fmt_p(welch.pvalue, eq=False)} |",
        f"| Kruskal-Wallis (rank-based) | H = {kw.statistic:.3f} | {fmt_p(kw.pvalue, eq=False)} |",
        "",
        "Pairwise Mann-Whitney tests, Holm-adjusted:",
        "",
        "| Pair | p (Holm) |",
        "|---|---:|",
        *[f"| {a} vs {b} | {fmt_p(q, eq=False)} |" for (a, b), q in zip(pairs, holm)],
        "",
        "**Reading.** The groups are very unequal in size and spread, and a few low-value refrigerated",
        "shipments have extreme ratios, which breaks the equal-variance assumption of the classic ANOVA.",
        "Welch's ANOVA and the rank-based Kruskal-Wallis test do not have that problem, so they are the",
        "ones to rely on. "
        + (
            "They show a significant difference between modes: the pairwise tests above show which modes differ. "
            "Waste-disposal runs are excluded, since they carry no saleable value to compare against."
            if min(welch.pvalue, kw.pvalue) < ALPHA
            else "Neither finds a significant difference between modes, so the visual gaps in the box plot are not evidence that one mode is cheaper relative to value."
        ),
        "",
    ]
    return lines


def plot_modes(groups: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    order = sorted(groups, key=lambda m: np.median(groups[m]))
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    ax.boxplot([groups[m] for m in order], orientation="horizontal", widths=0.5, showfliers=True,
               flierprops={"markersize": 3, "alpha": 0.5}, medianprops={"color": "#DC2626"})
    ax.set_yticks(range(1, len(order) + 1), [f"{m} (n={len(groups[m])})" for m in order])
    ax.set_xscale("log")
    ax.set_xlabel("Transport cost / value of goods (log scale)")
    ax.set_title("Meat shipments: transport cost ratio by mode", loc="left", fontsize=11)
    ax.grid(axis="x", alpha=0.3)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / "report" / "figures" / "transport_cost_ratio_by_mode.png")
    plt.close(fig)


def utilisation_vs_waste(prod, tr, producers, products) -> list[str]:
    prod = prod.merge(products[["ProductID", "ProductCategory"]], on="ProductID")
    prod["Year"] = pd.to_datetime(prod.ProductionDate).dt.year
    dairy = prod[prod.ProductCategory == "Dairy"]
    waste = tr[(tr.TransferType == "Waste Disposal") & (tr.TransferStatus == "Delivered")]
    waste = waste.merge(dairy[["BatchID", "ProducerID", "Year"]], on="BatchID")

    py = dairy.groupby(["ProducerID", "Year"], as_index=False).QuantityKg.sum()
    py = py.merge(waste.groupby(["ProducerID", "Year"]).QuantityKg.sum().rename("WasteKg").reset_index(), how="left")
    py = py.merge(producers[["ProducerID", "CapacityKgPerYear"]]).dropna(subset=["CapacityKgPerYear"])
    py["WasteKg"] = py.WasteKg.fillna(0)
    py["Utilisation"] = py.QuantityKg / py.CapacityKgPerYear
    py["WasteRate"] = py.WasteKg / py.QuantityKg

    r, p = stats.pearsonr(py.Utilisation, py.WasteRate)
    rho, p_s = stats.spearmanr(py.Utilisation, py.WasteRate)
    return [
        "## 3. Is capacity utilisation related to the waste rate? (Dairy)",
        "",
        "**Question.** Do dairy producers that run closer to full capacity in a year send a different",
        "share of their output to waste?",
        "",
        f"**Data.** {len(py)} producer-years (utilisation = kg produced in the year / annual capacity;",
        "waste rate = kg of the year's batches sent to waste / kg produced).",
        "",
        "| Test | Coefficient | p |",
        "|---|---:|---:|",
        f"| Pearson r | {r:.3f} | {fmt_p(p, eq=False)} |",
        f"| Spearman ρ | {rho:.3f} | {fmt_p(p_s, eq=False)} |",
        "",
        "**Reading.** "
        + (
            "There is a significant relationship."
            if min(p, p_s) < ALPHA
            else f"The relationship is weak and not significant at α = {ALPHA}. Running dairy plants harder is not "
            "linked to more (or less) food being thrown away in this data."
        ),
        "",
    ]


def fmt_p(p: float, eq: bool = True) -> str:
    if p < 0.001:
        return "< 0.001"
    return f"= {p:.3f}" if eq else f"{p:.3f}"


def main() -> None:
    prod, tr, producers, products = load()
    lines = ["# Statistical tests", "", "Generated by `analysis/statistical_tests.py` from the warehouse tables.", ""]
    lines += regression(prod, producers)
    lines += transport_modes(tr, products)
    lines += utilisation_vs_waste(prod, tr, producers, products)
    out = Path(__file__).with_name("results.md")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
