# Food Supply Chain Intelligence

**Empty shelves don't happen overnight. This project tracks food from farm to fridge so you can see the problem coming.**

*A Business Intelligence Systems course project · Ben-Gurion University of the Negev · 2026*

<p align="center">
  <img src="report/figures/powerbi_executive_overview.png" width="49%" alt="Power BI executive overview: import dependency, capacity utilization and landed cost">
  <img src="report/figures/powerbi_capacity.png" width="49%" alt="Power BI capacity utilization page: where capacity is idle and where it is close to the limit">
</p>

---

## The short version

Israel imports most of its food. That's fine until one supplier or one country has a bad year, and then the bread runs out. I wanted a system that answers two questions before that happens: *where is our food coming from*, and *how much room do local plants have to pick up the slack*.

So I built a full BI pipeline. It has an operational data model, a star-schema warehouse with a Python ETL and data-quality checks, a five-page Power BI report, statistical tests, and a forecasting prototype for supply stress.

| | |
|---|---|
| **Tools** | Python (pandas, statsmodels, SciPy, matplotlib, openpyxl) · Power BI (PBIP, TMDL, DAX) · Excel and Power Pivot (first version of the warehouse) · star-schema modelling |
| **Skills** | Data modelling · ETL and data-quality checks · KPI design · dashboard design · OLAP analysis · statistical testing · forecasting and scenario analysis |

## What the data says

All numbers are from the warehouse, January 2022 to September 2026.

| Indicator | Value | My read on it |
|---|---:|---|
| Delivered food that is imported | **88.4%** | Very dependent on imports. |
| Largest import source (United States) | **16.3%** of imports | Spread over 15 countries, which helps. |
| Capacity utilization, all producers (local and foreign) | **42.7%** | Well below the 85% planning target. |
| Capacity utilization, Israeli producers only | **39.3%** | Local plants have room to make more. |
| Least utilized category (all producers) | **Prepared food, 15.8%** | The most idle capacity relative to its size. |
| Remaining shelf life when food ships | **73.9%** | Most freshness survives the trip. |
| Food sent to waste | **0.5%** of production | Small overall, but concentrated in meat and dairy. |
| Landed cost per kg, imported vs. domestic | **ILS 28.9 vs. ILS 23.8** | Imports cost more per kilo. |

> **Heads up on the data.** The operational records are simulated to follow the data model over at least three years. The numbers show the method working. They aren't real statistics about Israel's food supply, and some are far from realistic (transport costs come out at 87% of food value). The forecasting inputs (population and food availability) are real.

## What I'd recommend

1. **Use local capacity before adding import sources.** Israeli fruit (22.8% utilized), food ingredient (26.3%) and vegetable (26.6%) producers have a lot of room left.
2. **Watch concentration by category, not just overall.** Imports come from 15 countries, but 79% of imported prepared food comes from one source. That's the first place to find a second supplier.
3. **Pick the transport mode per product.** For meat, sea freight and vans cost a much smaller share of value than refrigerated trucks.
4. **Go after waste where it piles up.** Meat and dairy make up over half of what gets thrown out.

## How it fits together

```
Operational source (TPS)  ──►  ETL (Python)  ──►  Star-schema warehouse  ──►  Power BI report
  production, batches,          data-quality        2 fact tables              5 pages, ~30 DAX
  transfers, waste              checks, cleaning    4 dimensions               measures
                                                          │
                                                          └──►  Statistical tests  ·  Supply-stress prototype
```

![Star schema](report/figures/star_schema.png)

## The Power BI report

Five pages, each answering one question. Here they are in order.

**Executive overview.** Management's view: how dependent are we on imports, and what do they cost compared with local food?

![Executive overview](report/figures/powerbi_executive_overview.png)

**Capacity utilization.** The planner's view. Fish and seafood is the most used category, and fruit and vegetables sit well below the 85% target. The table at the bottom right flags idle and nearly full producers.

![Capacity utilization](report/figures/powerbi_capacity.png)

**Supply sources and shelf life.** Which countries supply the most food, and how fresh it arrives. The United States is the largest import source (16.3%), and food arrives with 73.9% of its shelf life left.

![Supply sources and shelf life](report/figures/powerbi_sources.png)

**Production explorer (OLAP).** A pivot you can drill into: category, then country, then producer, and year, then quarter. Red cells are unusually low and green cells unusually high for that row.

![Production explorer](report/figures/powerbi_explorer.png)

**Waste and transport cost.** Where waste comes from, and how transport spend moves over time. The waste breakdown is a decomposition tree, so you can split it by category, district, country or producer.

![Waste and transport cost](report/figures/powerbi_waste.png)

To open the project yourself, install Power BI Desktop, open `powerbi/FoodSupplyChain.pbip`, point the **DataFolder** parameter at `data/warehouse`, and hit refresh. It's saved as text (PBIP format), so every measure and visual can be reviewed in Git.

![Transport cost ratio by mode](report/figures/transport_cost_ratio_by_mode.png)

## The statistics

| Question | Method | What came out |
|---|---|---|
| What is production volume associated with? | Multiple regression, robust (HC3) errors | R² = 0.42. Energy use and producer capacity are significant. |
| Does transport cost ratio differ by mode (meat)? | Welch's ANOVA and Kruskal-Wallis, plus pairwise tests | Yes, p < 0.001. Refrigerated trucks have the highest median cost share (0.71, vs. 0.21 for sea freight). |
| Is capacity utilization related to waste (dairy)? | Pearson and Spearman correlation | No clear link (r = -0.12, p = 0.14). |

Code: [`analysis/statistical_tests.py`](analysis/statistical_tests.py) · Full results: [`analysis/results.md`](analysis/results.md)

## The supply-stress early warning

This is the forward-looking part. It combines population and food-availability forecasts with the warehouse. The screenshot below is from the course prototype; its code isn't in this repo. For each food category and target year (2026–2035), it projects utilization under Low, Baseline and High demand scenarios. Then it scores each category on a 0–100 **Supply Stress Index** from capacity pressure, import exposure and source concentration, and suggests an action when a category is headed for trouble.

![Supply-stress model](report/figures/proactive_forecast_app.png)

## Repo map

| Folder | What's inside |
|---|---|
| [`report/`](report/) | The full written report (`report.md`) and figures |
| [`etl/`](etl/) | `build_warehouse.py`: builds the star schema and runs the data-quality checks |
| [`analysis/`](analysis/) | Statistical tests and their written results |
| [`data/warehouse/`](data/warehouse/) | Star-schema tables that Power BI reads (CSV, plus one Excel workbook) |
| [`data/raw/`](data/raw/) | Source workbooks: the operational data and the schema as first built in Excel |
| [`powerbi/`](powerbi/) | The Power BI project (PBIP, TMDL semantic model, PBIR report) |

## Run it yourself

```bash
pip install -r requirements.txt
python etl/build_warehouse.py        # rebuild data/warehouse from data/raw
python analysis/statistical_tests.py # regenerate the statistical results
```

The full story, with business context, decision analysis, the data model, KPI definitions and limitations, is in [`report/report.md`](report/report.md).
