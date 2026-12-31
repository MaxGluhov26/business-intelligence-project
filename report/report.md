---
title: "Food Supply Chain Intelligence"
subtitle: "A business intelligence and analytics system for food-security decisions"
author: "Business Intelligence Systems course project · Ben-Gurion University of the Negev · 2026"
---

# 1. Summary

Israel imports much of its food, so a disruption at a single supplier or country can reach store shelves quickly. This project builds a business intelligence and analytics (BI&A) system that tracks food from production through transport to consumption or waste, and turns those records into indicators that decision makers can act on.

What was built:

- **An operational data model** for production runs, batches, transfers between supply-chain agents, and waste.
- **A star-schema data warehouse** with two fact tables (production batches and transferred items), four dimensions, and a reproducible Python ETL with automated data-quality checks.
- **Four KPIs** grounded in the supply-chain performance literature: capacity utilization, production productivity, transport cost ratio and remaining shelf-life ratio, plus import dependency and source concentration for the strategic view.
- **A five-page Power BI report**: an executive dashboard, a tactical capacity report, a strategic sourcing report, an OLAP-style production explorer and a waste and logistics page.
- **Confirmatory statistics** (regression, Welch's ANOVA and Kruskal-Wallis, correlation) run in Python.
- **A proactive forecasting prototype** that combines Israeli population and food-availability data with the warehouse to flag product categories likely to come under supply stress.

Main findings on the project data:

| Finding | Value |
|---|---|
| Share of delivered food that is imported | 88.4% |
| Largest single import source (United States) | 16.3% of imports |
| Capacity utilization, Jan 2022 – Sep 2026, all producers | 42.7% (85% planning target) |
| Capacity utilization, Israeli producers only | 39.3% |
| Least utilized category (all producers) | Prepared Food, 15.8% |
| Average shelf life left when food is shipped | 73.9% |
| Food sent to waste, as a share of production | 0.5% |
| Landed cost per kg, imported vs. domestic | ILS 28.9 vs. ILS 23.8 |

Taken together, supply is spread over many countries, but import dependency is high and Israeli plants run well below capacity (39.3%). That points to room for more local production before new import sources are needed.

> **About the data.** The operational records are simulated. They were generated to follow the data model and mimic at least three years of activity, so the numbers illustrate the method and are not real statistics about Israel's food supply. The external data used for forecasting (population and food availability) is real.

# 2. Business context

## 2.1 The organization

The system is designed for a non-profit food-security initiative. Its users are researchers and public decision makers working on food security, agriculture, trade and supply chains. Success is measured by the quality and reliability of the information it produces, its ability to expose dependencies and risks along the supply chain, and the usefulness of its indicators for assessing Israel's position.

## 2.2 The business process

In the input–transformation–output view of an open system, the process sits mainly in the **transformation** stage. Raw materials become new food products (production), and products change location as they move along the chain (transfer). Raw materials and imported goods are inputs; food that reaches consumers or ends up as waste is output.

The example below follows bread made from Ukrainian wheat. Each step writes records to the operational database. Quality control at the bakery is a decision point: if part of a batch is defective, that part is sent to a waste facility and only the good loaves are sold.

![Business process: from wheat in Ukraine to bread in Israel](figures/process_flowchart.png)

## 2.3 Decisions the system supports

| | Operational | Tactical | Strategic |
|---|---|---|---|
| **Decision** | Choose the transport mode for a shipment. Affects cost, delivery time and whether food arrives before it expires. | Choose the producers and source countries that will supply a product over the coming months. Affects cost, availability and dependence on specific suppliers. | Decide whether to invest in more local production or to diversify import sources for essential foods, to reduce dependence on single countries or suppliers. |
| **Objective** | Minimize transport cost and time. | Minimize cost and supply risk while meeting demand. | Minimize long-term supply risk at acceptable cost and availability. |
| **Choice space** | Discrete (one of the available modes). | Discrete and continuous (which suppliers, how much from each). | Discrete and continuous (which sources, how much to invest). |
| **Constraints** | Quantity, destination, product shelf life, availability of vehicles. | Production capacity, costs, availability, demand. | Budget, production capacity, resources, available alternatives. |
| **Depends on other decisions** | Which suppliers were chosen at the tactical level, and the delivery dates promised to receivers. | Which countries trade is permitted with (trade policy, sanctions, agreements) and the strategic sourcing mix. | Government decisions on budgets and on subsidies for local producers, and agricultural and trade policy. |
| **Data in the system** | Quantity, transfer date, cost, mode, expiry date, sender and receiver locations. | Production quantities, producer capacity, production and transport costs, locations, transfer history. | Production sources, quantities, costs, capacity, flows between countries, supplier dependence. |
| **External data needed** | Transit times, distances, vehicle availability. | Expected demand, market prices, risk ratings. | Population and demand forecasts, geopolitical and climate risks, trade policy. |
| **Who uses it** | Logistics managers. | Supply-chain managers and analysts. | Government officials, planning bodies, food-security analysts. |
| **How often** | Daily, when planning and running shipments. | Monthly or quarterly supply planning. | Periodic, multi-year planning and policy reviews. |

# 3. Source data

The source is a transaction processing system (TPS) that records production, imports, exports and transfers of food. In a live system the data would be entered by the staff responsible for production and logistics. Here, the entity-relationship model was designed from the process analysis and the data was generated to fit it.

![Operational data model](figures/operational_erd.png)

| Table | Content | Rows |
|---|---|---:|
| AGENTS | Every party in the chain: ID, name, country, district, city. Specialized into the three tables below. | 968 |
| PRODUCERS | Producer type, annual capacity, date established. | 233 |
| CONSUMERS | Household size or organization, socio-economic rank. | 720 |
| WASTES | Waste type handled and disposal method. | 15 |
| PRODUCTS | Name, category, calories, fat and protein per 100 g. | 320 |
| PRODUCTIONS | One production run: date, cost (ILS), hours, energy (kWh), machines, producer, product. | 1,118 |
| BATCHES | Batches produced by a run: expiry date, quantity (kg), unit price (ILS/kg). | 2,909 |
| TRANSFERS | One shipment: date, type, transport mode, cost, status, sender, receiver. | 2,500 |
| TRANSFERRED_ITEMS | A quantity taken from one batch in one shipment, with its discount. | 5,000 |

Transfer types are Regular Supply, Import, Donation and Waste Disposal. Transport modes are Standard Truck, Refrigerated Truck, Van, Sea Freight and Air Freight. Statuses are Scheduled, In Transit, Delivered and Cancelled. The raw workbook is in `data/raw/operational_source_data.xlsx`.

# 4. Data warehouse

## 4.1 Design

The warehouse is a star schema with two business processes at their natural grain:

- **FactProduction**, one row per **batch**. A batch is the line-level detail of a production run (a transaction detail, like an order line), not a descriptive entity, so it belongs in the fact table rather than in a dimension. The run's cost, hours and energy were allocated to its batches in proportion to quantity, which keeps every measure additive at batch level.
- **FactTransfer**, one row per **transferred item**: the quantity from one batch in one shipment. The shipment header (date, type, mode, status, sender, receiver) was flattened onto its items, and the shipment's transport cost was split evenly across them.

Dimensions describe the context and are referenced only by facts:

- **DimProduct**: product, category, calories and a Low/Medium/High calorie band. Slowly changing dimension (SCD) type 1, since corrections overwrite and history is not needed.
- **DimProducer**: the producing agent, which is also the sender of every transfer. It holds the geographic hierarchy Country → District → City → Producer, annual capacity, and a Small/Medium/Large size band. SCD type 2 is the right policy in production, because capacity and ownership changes matter for historical analysis; the simulated data has one version per producer.
- **DimReceiver**: consumers (households and organizations) and waste facilities.
- **DimDate**: calendar with Year → Quarter → Month → Date. It plays several roles: production date and transfer date are active relationships, and FactTransfer's production date is an inactive one used for the waste rate.

![Star schema](figures/star_schema.png)

## 4.2 Derived fields

| Table | Field | Definition |
|---|---|---|
| FactProduction | BatchValueILS | QuantityKg × UnitPriceILS |
| FactProduction | ShelfLifeDays | ExpirationDate − ProductionDate |
| FactProduction | MachineHours | ProductionHours × Machines |
| FactTransfer | TransferredValueILS | QuantityKg × batch UnitPriceILS (before discount) |
| FactTransfer | DiscountedValueILS | TransferredValueILS × (1 − DiscountRate) |
| FactTransfer | RemainingShelfLifeDays | Batch ExpirationDate − TransferDate |
| FactTransfer | RemainingShelfLifeRatio | RemainingShelfLifeDays / ShelfLifeDays |
| FactTransfer | DaysFromProductionToTransfer | TransferDate − ProductionDate |
| FactTransfer | IsImport | Sender is located outside Israel |
| DimProducer | ProducerSize | Small < 5 t/year ≤ Medium < 50 t/year ≤ Large |

## 4.3 ETL and data quality

The first version of the warehouse was built in Excel and Power Pivot. `etl/build_warehouse.py` now rebuilds it from that workbook in one step, writes one CSV per table to `data/warehouse/`, and stops if any check fails. Problems it fixes:

| Problem in the Excel version | Fix |
|---|---|
| Two stray rows at the bottom of the production fact (one blank, one holding the value 512). | Rows without a batch or producer key are dropped. |
| Auto-generated Hebrew date-part columns inside the fact table. | Removed; dates come from DimDate. |
| All 233 producers classed as SMALL, because the size thresholds (500,000 and 1,500,000 t) were far above the data's range (1–662 t). | Bands re-fit to the data: 120 small, 77 medium, 18 large. |
| 18 producers with capacity 0, which made their utilization infinite. | Treated as "not reported" and left out of the utilization KPI. |
| Transfers reached products only through the production fact (a fact-to-fact join). | ProductID and ProductionDate copied onto each transfer line. |
| Inconsistent names (e.g. `RecieverID`), units not stated. | Standard names with units (`QuantityKg`, `TransportCostILS`). |

Checks: unique keys in every table, every foreign key matches a dimension row, positive quantities and shelf lives, discounts between 0 and 1, no transfer dated before its batch was produced, and expired food appears only in waste-disposal transfers. All pass.

Between the operational extract and the warehouse the simulated batch quantities were scaled by two thirds and producer capacities were re-drawn, so utilization falls in a realistic range. The warehouse is therefore the source of truth for every figure in this report.

# 5. Key performance indicators

| | Capacity Utilization | Production Productivity | Transport Cost Ratio | Remaining Shelf-Life Ratio |
|---|---|---|---|---|
| **Meaning** | Share of available production capacity actually used. Shows spare capacity and overload. | Food produced per machine-hour. Compares the efficiency of producers, products and periods. | Transport cost as a share of the value of the food moved. Compares modes, routes and suppliers whatever the shipment value. | Share of a product's original shelf life still left when it ships. Compares freshness across products with very different shelf lives. |
| **Formula** | kg produced ÷ (annual capacity × months in period ÷ 12) | Σ QuantityKg ÷ Σ MachineHours | Σ TransportCostILS ÷ Σ TransferredValueILS | average of RemainingShelfLifeDays ÷ ShelfLifeDays |
| **Unit** | % | kg per machine-hour | % | % |
| **Source** | Gunasekaran et al. (2004) list capacity utilization among the key production metrics. | Beamon (1999) and Gunasekaran et al. (2004) include resource-productivity measures. | Aramyan et al. (2006) list distribution cost among efficiency indicators for agri-food chains. | Hertog et al. (2014) model remaining shelf life for first-expired-first-out management. |
| **Decision** | Tactical: which producers can take on more volume. Strategic: whether local capacity is the constraint. | Tactical supplier choice; strategic choice of where extra local output is cheapest to get. | Operational choice of transport mode; tactical choice of source country. | Operational: whether a cheap, slow mode leaves too little shelf life. Tactical: sources that deliver consistently short-dated food. |
| **Type** | Efficiency | Efficiency | Efficiency (lower is better) | Effectiveness |
| **BSC perspective** | Internal business process | Internal business process | Financial | Customer |

Two indicators support the strategic view:

- **Import Dependency**: imported kg ÷ all delivered kg (waste disposal excluded). The report compares it with a 40% planning limit.
- **Top Source Country Share**: imports from the largest source country ÷ all imports. It measures concentration risk.

Supply KPIs count delivered shipments only and leave out waste disposal, which has no customer and no saleable value. Capacity utilization is pro-rated to the months selected, so a quarter is compared with a quarter of the annual capacity. An earlier version divided total output by annual capacity regardless of period length, which produced values above 600%.

# 6. Power BI report

The Power BI project is in `powerbi/`. It is saved in the text-based PBIP format (TMDL semantic model, PBIR report), so every measure and visual can be reviewed in Git. To open it, install Power BI Desktop, open `powerbi/FoodSupplyChain.pbip`, set the **DataFolder** parameter to the full path of `data/warehouse`, and refresh.

The semantic model holds the six warehouse tables, single-direction one-to-many relationships, and about 30 DAX measures with descriptions and display folders. Implicit measures are turned off, so every number on a page comes from a defined measure.

## 6.1 Executive Overview (dashboard)

For senior management: how dependent is supply on imports, how much local capacity is in use, and what do imported and domestic food cost? KPI cards sit at the top. Two gauges compare import dependency with its 40% limit and utilization with its 85% target. A line chart tracks landed cost per kg for domestic and imported supply by quarter, and two bar charts break utilization down by product category and imports by source country. Year, category and origin slicers filter every visual, and clicking a bar cross-filters the page.

## 6.2 Capacity Utilization (tactical report)

For production planners who balance load between producers. The page answers four questions with four visuals: how utilization moved quarter by quarter against the 85% target, which product categories have idle capacity, which producer countries do, and which individual producers are idle or near full (a ranked table with red-to-green highlighting). Slicers for year, category and country narrow the view.

## 6.3 Supply Sources and Shelf Life (strategic report)

For decisions on diversifying imports. A scatter chart places each supplier country by volume supplied (x) and shelf life left on arrival (y), with bubble size for the number of shipments and colour for domestic or imported. Countries in the top right supply a lot and arrive fresh. A matrix ranks source countries within each product category, and a bar chart compares shelf life by transport mode. A card shows how concentrated imports are.

## 6.4 Production Explorer (OLAP)

For analysts checking whether production is stable and whether it depends on a few producers. The centre of the page is a pivot matrix: rows drill from product category to producer country to individual producer, columns drill from year to quarter, and the cells show tons produced. Each cell is coloured by how far it sits from that row's usual quarter, red well below and green well above, so breaks and spikes stand out. A monthly trend line and a capacity-versus-actual chart by country complete the page.

## 6.5 Waste and Logistics (advanced visuals)

- **Decomposition tree** for food waste. The analyst splits total waste by product category, waste-site district, source country or producer, in any order, and Power BI can also pick the split with the highest value. This replaces a chord diagram: it answers the same "which category in which district" question, adds more levels, and stays readable with many categories.
- **Heat map** of waste tons by waste-site district and product category.
- **Stacked area chart** of transport cost by product category over time. The axis starts at zero, so each band's height is a real amount and the top edge is total spend. A streamgraph centres the bands around a moving baseline, which hides those values, so the stacked area is the better choice here.

# 7. Statistical analysis

All tests are in `analysis/statistical_tests.py` and use the warehouse tables. Full output is in `analysis/results.md`.

## 7.1 What is production volume associated with?

Multiple linear regression on 1,090 production runs. Dependent variable: kg produced in the run. Predictors: machine hours, energy (kWh) and the producer's annual capacity.

- H₀: none of the predictors is associated with production volume.
- H₁: at least one predictor is associated with production volume.

| Predictor | Coefficient | Robust SE | p | Standardized β | VIF |
|---|---:|---:|---:|---:|---:|
| Machine hours | 7.845 | 8.294 | 0.344 | 0.06 | 1.67 |
| Energy (kWh) | 1.606 | 0.470 | < 0.001 | 0.26 | 2.04 |
| Capacity (kg/year) | 0.070 | 0.014 | < 0.001 | 0.42 | 1.55 |

R² = 0.416, adjusted R² = 0.414, F(3, 1086) = 257.6, p < 0.001. H₀ is rejected.

The model explains about 42% of the variation in run size. Because the residual spread grows with run size (Breusch-Pagan p < 0.001), standard errors are heteroskedasticity-robust (HC3). With those, energy use and producer capacity are significantly associated with output, and machine hours are not (with ordinary standard errors machine hours sit on the edge, p = 0.0497). The VIFs show the predictors are not redundant.

Regression shows association, not cause. Larger runs come from larger producers and use more energy, but the model does not show that adding energy or machine time would by itself raise output. For planning more local production, the practical point is that capacity is the factor most strongly linked to volume, so expanding output means looking at capacity, not only at running existing plants longer.

## 7.2 Does the transport cost ratio differ between transport modes? (meat)

Comparison of the transport cost ratio of delivered meat shipments across transport modes. Waste-disposal runs are excluded, since they carry no saleable value to compare against.

- H₀: the ratio has the same distribution in every mode.
- H₁: at least one mode differs.

![Transport cost ratio of meat shipments by mode](figures/transport_cost_ratio_by_mode.png)

| Mode | Shipments | Median ratio |
|---|---:|---:|
| Refrigerated Truck | 468 | 0.71 |
| Van | 41 | 0.31 |
| Air Freight | 16 | 0.62 |
| Sea Freight | 10 | 0.21 |

| Test | Statistic | p |
|---|---:|---:|
| One-way ANOVA (assumes equal variances) | F = 0.53 | 0.661 |
| Welch's ANOVA | F = 10.67 | < 0.001 |
| Kruskal-Wallis | H = 36.36 | < 0.001 |

The groups differ hugely in size (468 refrigerated shipments, 10 by sea) and in spread: a few low-value refrigerated shipments have ratios above 100%, which gives that group a standard deviation of 11.8 against 0.1 for sea freight. Classic ANOVA assumes equal variances, so its result is not reliable here. Welch's ANOVA and the rank-based Kruskal-Wallis test do not need that assumption, and both reject H₀.

Holm-adjusted pairwise tests show that sea freight and vans are cheaper relative to value than refrigerated trucks and air freight (all p ≤ 0.021), and that the cheaper pair and the more expensive pair do not differ from each other. For meat, which mostly needs refrigeration, this is a trade-off between cost and cold-chain requirements, not a free saving.

The first version of this analysis used classic ANOVA, included waste-disposal shipments, and concluded that the modes did not differ. Correcting both points reverses that conclusion.

## 7.3 Is capacity utilization related to the waste rate? (dairy)

Correlation across 158 dairy producer-years. Utilization is kg produced in the year divided by annual capacity. The waste rate is kg from that year's batches sent to waste divided by kg produced.

- H₀: no correlation (ρ = 0).
- H₁: ρ ≠ 0.

| Test | Coefficient | p |
|---|---:|---:|
| Pearson r | −0.117 | 0.143 |
| Spearman ρ | −0.050 | 0.534 |

H₀ is not rejected. The relationship is weak and not significant: dairy plants that run closer to capacity do not send a noticeably different share of output to waste. Higher utilization of existing dairy capacity is therefore not tied to more food loss in this data.

# 8. Proactive BI: supply-stress early warning

**Question:** which food categories are likely to come under supply pressure in a chosen future year, given growth in demand, current capacity, import dependency and concentration of sources? And what can managers do about it in advance?

**External data:** Israel's population (World Bank, via FRED) and food availability per capita from the Central Bureau of Statistics food balance sheet, joined to the warehouse.

The course prototype's code is not included in this repository; the method and a screenshot are below.

**Method:**

1. Simple, transparent forecasting models for population and food availability per capita are compared by backtesting on held-out years, using MAPE and MAE. The best model drives three scenarios: Low, Baseline and High.
2. Demand pressure for target year *t*: (Population_t × FoodAvailability_t) ÷ (Population_base × FoodAvailability_base).
3. Projected utilization_t = current utilization × demand pressure_t.
4. **Supply Stress Index (SSI)**, 0–100 = 0.40 × capacity pressure + 0.30 × import exposure + 0.30 × source concentration. Below 40 is low risk, 40–60 medium, above 60 high.
5. When projected utilization passes the 85% planning target, the tool computes the capacity increase needed: max(projected utilization ÷ 0.85 − 1, 0). It then names the dominant risk driver and recommends an action, such as adding capacity or pre-contracting alternative import sources.

The user picks a scenario, a target year (2026–2035) and a category. The model shows the demand-pressure forecast, the SSI for every category, the weighted drivers of each score and a recommended action.

![Proactive supply-stress tool](figures/proactive_forecast_app.png)

# 9. Recommendations

1. **Use local capacity before adding import sources.** Israeli plants run at 39% of capacity, and imports make up 88% of delivered food. Among Israeli producers, fruit (22.8%), food ingredient (26.3%) and vegetables (26.6%) have the most room.
2. **Watch import concentration by category, not only overall.** Imports come from 15 countries and the largest supplies only 16%, but several categories lean on one country: 79% of imported prepared food, 68% of imported fish and seafood and 67% of imported eggs come from a single source. These are the first candidates for a second supplier.
3. **Choose transport mode per product.** For meat, sea freight and vans cost a smaller share of value than refrigerated trucks and air, and air and sea freight deliver the freshest food on arrival. Where the cold chain allows, routing more volume by sea lowers cost without losing shelf life.
4. **Target waste where it concentrates.** Meat and dairy account for over half of the food sent to waste. The decomposition tree shows which producers and districts drive it.

# 10. Limitations

- The operational data is simulated, so the findings illustrate the approach and are not statements about real suppliers.
- Capacity is recorded once per producer. Utilization by product category divides a producer's whole capacity across everything it makes, so category figures are approximate.
- The waste rate counts only waste recorded as transfers to waste facilities, not losses that were never shipped.
- The regression and correlation are observational. They describe associations in this data, not effects of intervening.

# 11. References

- Aramyan, L. H., Ondersteijn, C. J. M., van Kooten, O., & Oude Lansink, A. G. J. M. (2006). Performance indicators in agri-food production chains. In *Quantifying the Agri-Food Supply Chain* (pp. 47–64). Springer. https://doi.org/10.1007/1-4020-4693-6_5
- Beamon, B. M. (1999). Measuring supply chain performance. *International Journal of Operations & Production Management, 19*(3), 275–292. https://doi.org/10.1108/01443579910249714
- Gunasekaran, A., Patel, C., & McGaughey, R. E. (2004). A framework for supply chain performance measurement. *International Journal of Production Economics, 87*(3), 333–347. https://doi.org/10.1016/j.ijpe.2003.08.003
- Hertog, M. L. A. T. M., Uysal, I., McCarthy, U., Verlinden, B. M., & Nicolaï, B. M. (2014). Shelf life modelling for first-expired-first-out warehouse management. *Philosophical Transactions of the Royal Society A, 372*(2017), 20130306. https://doi.org/10.1098/rsta.2013.0306
