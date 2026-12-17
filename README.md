# Food Supply Chain Intelligence

**A business intelligence system that traces food from production to shelf, and turns those records into sourcing, capacity and waste indicators.**

*Business Intelligence Systems course project · Ben-Gurion University of the Negev · 2026*

![Business process: from wheat in Ukraine to bread in Israel](report/figures/process_flowchart.png)

---

## At a glance

| | |
|---|---|
| **Problem** | Israel imports most of its food, so one disruption at a single supplier or country can quickly reach store shelves. |
| **What I built** | An operational data model, a star-schema warehouse with a reproducible Python ETL, a five-page Power BI report, statistical tests, and a proactive supply-stress early-warning tool. |
| **Tools** | Python (pandas, statsmodels, SciPy, matplotlib, openpyxl) · Power BI (PBIP, TMDL, DAX) · Excel / Power Pivot · star-schema modelling |
| **Skills shown** | Data modelling · ETL and data-quality checks · KPI design · dashboard design · OLAP analysis · statistical testing · forecasting and scenario analysis |

## Key results

Computed from the warehouse (January 2022 to September 2026).

| Indicator | Value | What it means |
|---|---:|---|
| Share of delivered food that is imported | **88.4%** | Import dependency is high. |
| Largest single import source (United States) | **16.3%** of imports | Supply is spread over 15 countries. |
| Average capacity utilization | **42.7%** | Local plants run well below the 85% planning target. |
| Category with the most idle capacity | **Prepared food, 15.8%** | The first place to add local volume. |
| Remaining shelf life when food ships | **73.9%** | Most of the freshness survives transport. |
| Food sent to waste | **0.5%** of production | Waste is concentrated in meat and dairy. |
| Landed cost per kg, imported vs. domestic | **ILS 28.9 vs. ILS 23.8** | Imports cost more per kilogram. |

> **About the data.** The operational records are simulated to follow the data model over at least three years of activity. The numbers illustrate the method. They are not statistics about Israel's food supply. The external forecasting data (population and food availability) is real.

## Recommendations from the analysis

1. **Use local capacity before adding import sources.** Prepared food, fruit and vegetables have the most idle capacity.
2. **Watch import concentration by category.** Several categories depend on one country. For example, 79% of imported prepared food comes from a single source.
3. **Choose transport mode per product.** For meat, sea freight and vans cost a smaller share of value than refrigerated trucks and air.
4. **Target waste where it concentrates.** Meat and dairy account for over half of the food sent to waste.

## Architecture

```
Operational source (TPS)  ──►  ETL (Python)  ──►  Star-schema warehouse  ──►  Power BI report
  production, batches,          data-quality        2 fact tables              5 pages, ~30 DAX
  transfers, waste              checks, cleaning    4 dimensions               measures
                                                          │
                                                          └──►  Statistical tests  ·  Supply-stress forecast
```

![Star schema](report/figures/star_schema.png)

## Power BI report

| Page | Audience | Question it answers |
|---|---|---|
| **Executive overview** | Senior management | How dependent is supply on imports, and what do imported and domestic food cost? |
| **Capacity utilization** | Production planners | Which product categories and producers have idle or overloaded capacity? |
| **Supply sources & shelf life** | Strategic planners | Which source countries are concentrated, and how fresh is food on arrival? |
| **Production explorer (OLAP)** | Analysts | Is production stable, or does it depend on a few producers? |
| **Waste & logistics** | Analysts | Where does waste concentrate, and how does transport cost change over time? |

To open it, install Power BI Desktop, open `powerbi/FoodSupplyChain.pbip`, set the **DataFolder** parameter to the full path of `data/warehouse`, and refresh. The project uses the text-based PBIP format, so measures and visuals can be reviewed in Git.

![Transport cost ratio by mode](report/figures/transport_cost_ratio_by_mode.png)

## Statistical analysis

| Question | Method | Result |
|---|---|---|
| What is production volume associated with? | Multiple regression with robust (HC3) errors | R² = 0.42. Energy use and producer capacity are significant. |
| Does transport cost ratio differ by mode (meat)? | Welch's ANOVA and Kruskal-Wallis, with pairwise tests | Significant difference (p < 0.001). Refrigerated trucks have the highest median cost share (0.71 vs. 0.21 for sea freight). |
| Is capacity utilization related to waste (dairy)? | Pearson and Spearman correlation | Weak and not significant (r = -0.12, p = 0.14). |

Scripts: [`analysis/statistical_tests.py`](analysis/statistical_tests.py) · Results: [`analysis/results.md`](analysis/results.md)

## Proactive BI: supply-stress early warning

A forecasting tool that combines population and food-availability forecasts with the warehouse. For each food category and target year (2026–2035), it projects utilization under Low, Baseline and High demand scenarios. It then computes a **Supply Stress Index** (0–100) from capacity pressure, import exposure and source concentration, and recommends an action.

![Proactive supply-stress tool](report/figures/proactive_forecast_app.png)

## Repository map

| Folder | Contents |
|---|---|
| [`report/`](report/) | Full written report (`report.md`) and figures |
| [`etl/`](etl/) | `build_warehouse.py`: builds the star schema, runs data-quality checks |
| [`analysis/`](analysis/) | Statistical tests and their written results |
| [`data/warehouse/`](data/warehouse/) | Star-schema tables read by Power BI (CSV and one Excel workbook) |
| [`data/raw/`](data/raw/) | Source workbooks: the operational data and the schema as first built in Excel |
| [`powerbi/`](powerbi/) | Power BI project (PBIP, TMDL semantic model, PBIR report) |

## Run it

```bash
pip install -r requirements.txt
python etl/build_warehouse.py        # rebuild data/warehouse from data/raw
python analysis/statistical_tests.py # regenerate the statistical results
```

## Read more

The full report, [`report/report.md`](report/report.md), covers the business context, decision analysis, data model, KPI definitions and limitations.
