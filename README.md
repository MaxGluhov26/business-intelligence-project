# Food Supply Chain Intelligence

**Where does a country's food come from, and how much room do local producers have to make more of it?** A star-schema warehouse, a five-page Power BI report and three statistical tests built to answer that.

*Business Intelligence Systems course · Ben-Gurion University of the Negev · 2026 · a group project in which I did almost all of the building*

<p align="center">
  <img src="report/figures/powerbi_executive_overview.png" width="49%" alt="Power BI executive overview: import dependency, capacity utilization and landed cost">
  <img src="report/figures/powerbi_capacity.png" width="49%" alt="Power BI capacity utilization page">
</p>

**Tools:** Power BI (PBIP, TMDL, DAX) · Python (pandas, statsmodels, SciPy) · Excel and Power Pivot · star-schema modelling

> **The operational data is simulated.** Treat the numbers as a demonstration of the method, not as facts about Israel's food supply. Some are far from realistic: transport costs come out at 87% of food value.

## What's worth a look

### 1. A Power BI model you can read in Git

The model is saved as text, so you don't need Power BI to review it. It has two fact tables, four dimensions (the date one plays two roles) and documented DAX measures. Capacity utilization is pro-rated to the selected period, and a plant that makes several categories has its capacity split between them by output, so it isn't counted once per category:

```dax
measure 'Available Capacity (kg)' =
    VAR Months = [Months in Period]
    VAR Producers =
        CALCULATETABLE (
            SUMMARIZE ( FactProduction, DimProducer[ProducerID], DimProducer[CapacityKgPerYear] ),
            REMOVEFILTERS ( DimDate )
        )
    RETURN
        SUMX (
            Producers,
            VAR InScope = CALCULATE ( [Produced Qty (kg)], REMOVEFILTERS ( DimDate ) )
            VAR AllOutput = CALCULATE ( [Produced Qty (kg)], REMOVEFILTERS ( DimDate ), REMOVEFILTERS ( DimProduct ) )
            RETURN DimProducer[CapacityKgPerYear] * DIVIDE ( InScope, AllOutput )
        ) * Months / 12
```

See the [production measures](powerbi/FoodSupplyChain.SemanticModel/definition/tables/FactProduction.tmdl) and [supply measures](powerbi/FoodSupplyChain.SemanticModel/definition/tables/FactTransfer.tmdl).

![Star schema](report/figures/star_schema.png)

### 2. Picking the right test changed the answer

Does transport cost, as a share of food value, differ between transport modes for meat? A classic ANOVA says no (p = 0.66). But one group has 468 shipments, another has 10, and their spreads are wildly different, which breaks the test's assumptions. Welch's ANOVA and Kruskal-Wallis both say yes (p < 0.001), and Holm-adjusted pairwise tests show sea freight and vans below refrigerated trucks and air.

![Transport cost ratio by mode](report/figures/transport_cost_ratio_by_mode.png)

I also ran a regression on production volume (robust HC3 errors, R² = 0.42, read as association and not cause) and a correlation between dairy utilization and waste (no clear link). [Code](analysis/statistical_tests.py) · [Results](analysis/results.md)

### 3. Data-quality problems caught in the ETL

[`build_warehouse.py`](etl/build_warehouse.py) turns the first Excel version of the warehouse into clean tables and stops if a check fails. Along the way it fixes:

- all 233 producers classed as "small", because the size thresholds were far above every producer
- 18 producers with zero capacity, which made their utilization infinite
- a fact-to-fact join between transfers and production

### 4. Built around decisions

Each page starts from someone's question: which [operational, tactical or strategic decision](report/report.md#23-decisions-the-system-supports) it supports and which KPI answers it.

## What the data says

Warehouse data, January 2022 to September 2026.

| Indicator | Value |
|---|---:|
| Delivered food that is imported | **88.4%** |
| Largest import source (United States), share of imports | **16.3%** |
| Capacity utilization, Israeli producers | **39.3%** |
| Capacity utilization, all producers | **42.7%** (target 85%) |
| Food sent to waste, share of production | **0.5%** |
| Average landed cost per kg, imported vs. domestic | **ILS 28.9 vs. 23.8** |

What I'd do with it:

1. **Use idle local capacity before adding import sources.** Among Israeli producers, meat (34.5%), fruit (36.0%) and vegetables (37.1%) have plenty of room across 10 to 17 producers each. Oil and eggs are lower still, but rest on one or two producers.
2. **Check concentration category by category.** Imports come from 15 countries, yet 79% of imported prepared food comes from one country.
3. **Go after waste where it piles up.** Meat and dairy are more than half of it.

## The other report pages

![Supply sources and shelf life](report/figures/powerbi_sources.png)

![Production explorer](report/figures/powerbi_explorer.png)

![Waste and transport cost](report/figures/powerbi_waste.png)

## How it fits together

```
Operational data model ──► Excel / Power Pivot star schema ──► Python cleanup and checks ──► Power BI
                                                                          │
                                                                          └──► statistical tests
```

## Run it

```bash
pip install -r requirements.txt
python etl/build_warehouse.py        # rebuild data/warehouse from the Excel star schema
python analysis/statistical_tests.py # regenerate the statistical results
```

For the report, open `powerbi/FoodSupplyChain.pbip` in Power BI Desktop, set the **DataFolder** parameter to the full path of `data/warehouse`, and refresh.

The full write-up, with the business process, data model, KPI definitions and limitations, is in [`report/report.md`](report/report.md).
