"""Build the clean star-schema warehouse used by the Power BI model.

Input : data/raw/excel_star_schema.xlsx  (the first version of the star schema, built in Excel / Power Pivot)
Output: data/warehouse/*.csv                  (one file per table, read by Power BI)
        data/warehouse/star_schema.xlsx       (same tables in one workbook)

What the script fixes on top of the Excel version:
  * removes the empty / stray rows at the bottom of F_PRODUCTIONS and the
    auto-generated Hebrew date-part columns that Excel added to the fact table;
  * standardises column names (e.g. RecieverID -> ReceiverID) and units in the names;
  * splits the single agent dimension into the two roles it plays
    (DimProducer = production / sender side, DimReceiver = consumers and waste sites);
  * treats a producer capacity of 0 as "unknown" instead of a real value
    (it would otherwise make capacity utilisation infinite);
  * re-derives ProducerSize: the original thresholds (500k / 1.5M tons) were far above
    every producer in the data, so all 233 producers came out "SMALL";
  * copies ProductID / ProductionDate / ShelfLifeDays from the batch onto each transfer
    line so that FactTransfer joins the dimensions directly (no fact-to-fact join);
  * adds IsImport (supplier outside Israel) and a calendar dimension;
  * runs data-quality checks (unique keys, referential integrity, ranges) and stops on failure.

Run:  python etl/build_warehouse.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "excel_star_schema.xlsx"
OUT = ROOT / "data" / "warehouse"

HOME_COUNTRY = "Israel"
# Producer size bands, in metric tons of annual capacity (fit to the data's range: 1-662 t)
SIZE_BANDS = [(5, "Small"), (50, "Medium"), (float("inf"), "Large")]


def load() -> dict[str, pd.DataFrame]:
    return pd.read_excel(RAW, sheet_name=["F_PRODUCTIONS", "F_TRANSFERS", "D_AGENTS", "D_PRODUCTS"])


def build_products(raw: pd.DataFrame) -> pd.DataFrame:
    return raw[["ProductID", "ProductName", "ProductCategory", "Calories", "CalorieCategory"]].rename(
        columns={"Calories": "CaloriesPer100g"}
    ).assign(CalorieCategory=lambda d: d.CalorieCategory.str.title())


def size_band(tons: float) -> str | None:
    if pd.isna(tons):
        return None
    return next(label for limit, label in SIZE_BANDS if tons < limit)


def build_producers(agents: pd.DataFrame) -> pd.DataFrame:
    p = agents[agents.AgentType == "Producer"].copy()
    cap = p.ProducerCapacity.where(p.ProducerCapacity > 0)  # 0 = not reported
    return pd.DataFrame(
        {
            "ProducerID": p.AgentID,
            "ProducerName": p.AgentName,
            "ProducerType": p.ProducerType,
            "Country": p.Country,
            "District": p.District,
            "City": p.City,
            "Origin": p.Country.eq(HOME_COUNTRY).map({True: "Domestic", False: "Imported"}),
            "CapacityTonsPerYear": cap,
            "CapacityKgPerYear": cap * 1000,
            "ProducerSize": cap.map(size_band),
            "EstablishedDate": p.ProducerEstablish.dt.date,
        }
    ).sort_values("ProducerID")


def build_receivers(agents: pd.DataFrame) -> pd.DataFrame:
    r = agents[agents.AgentType.isin(["Consumer", "Waste"])].copy()
    is_org = r.ConsumerSocio.eq("Company / Organization / Institution")
    return pd.DataFrame(
        {
            "ReceiverID": r.AgentID,
            "ReceiverName": r.AgentName,
            "ReceiverType": r.AgentType.map({"Consumer": "Consumer", "Waste": "Waste facility"}),
            "ConsumerSegment": r.ConsumerSocio.where(~is_org, "Organization"),
            "HouseholdSize": r.ConsumerPopulation.where(r.ConsumerPopulation > 0).astype("Int64"),
            "WasteType": r.WasteType,
            "DisposalMethod": r.WasteMethod,
            "Country": r.Country,
            "District": r.District,
            "City": r.City,
        }
    ).sort_values("ReceiverID")


def build_production(raw: pd.DataFrame) -> pd.DataFrame:
    f = raw.dropna(subset=["BatchID", "ProducerID"]).copy()  # drops the blank / stray rows at the bottom
    f["Production_Date"] = pd.to_datetime(f.Production_Date)
    out = pd.DataFrame(
        {
            "BatchID": f.BatchID.astype(int),
            "ProductionID": f.ProductionID.astype(int),
            "ProducerID": f.ProducerID.astype(int),
            "ProductID": f.ProductID.astype(int),
            "ProductionDate": f.Production_Date.dt.date,
            "ExpirationDate": f.Expiration_Date.dt.date,
            "ShelfLifeDays": f.ShelfLifeDays.astype(int),
            "QuantityKg": f.Quantity.round(2),
            "UnitPriceILS": f.Unit_Price,
            "BatchValueILS": (f.Quantity * f.Unit_Price).round(2),
            # cost, time and energy of a production run were allocated to its batches by quantity
            "ProductionCostILS": f.ProductionCost,
            "ProductionHours": f.ProductionTime,
            "EnergyKWh": f.ProductionEnergy,
            "Machines": f.Machines.astype(int),
            "MachineHours": (f.ProductionTime * f.Machines).round(2),
        }
    )
    return out.sort_values("BatchID")


def build_transfers(raw: pd.DataFrame, production: pd.DataFrame, producers: pd.DataFrame) -> pd.DataFrame:
    t = raw.copy()
    batch = production.set_index("BatchID")
    origin = producers.set_index("ProducerID").Origin
    out = pd.DataFrame(
        {
            "ItemID": t.ItemID,
            "TransferID": t.TransferID,
            "BatchID": t.BatchID,
            "ProductID": t.BatchID.map(batch.ProductID),
            "SenderID": t.SenderID,
            "ReceiverID": t.RecieverID,
            "TransferDate": t.Transfer_Date.dt.date,
            "ProductionDate": t.BatchID.map(batch.ProductionDate),
            "TransferType": t.Transfer_Type,
            "TransportMode": t.Transport_Mode,
            "TransferStatus": t.TransferStatus,
            "IsImport": t.SenderID.map(origin).eq("Imported"),
            "QuantityKg": t.Item_Quantity,
            "DiscountRate": t.Discount,
            # transport cost of a shipment, split evenly over its lines (done in the Excel ETL)
            "TransportCostILS": t.Transfer_Cost.round(2),
            "TransferredValueILS": t.TransferredValue.round(2),
            "DiscountedValueILS": t.DiscountedItemValue.round(2),
            "ShelfLifeDays": t.BatchID.map(batch.ShelfLifeDays),
            "RemainingShelfLifeDays": t.RemainingShelfLifeDays,
            "DaysFromProductionToTransfer": t.DaysFromProductionToTransfer,
        }
    )
    out["RemainingShelfLifeRatio"] = (out.RemainingShelfLifeDays / out.ShelfLifeDays).round(4)
    return out.sort_values("ItemID")


def build_dates(*cols: pd.Series) -> pd.DataFrame:
    dates = pd.concat([pd.to_datetime(c) for c in cols])
    rng = pd.date_range(f"{dates.min().year}-01-01", f"{dates.max().year}-12-31", freq="D")
    d = pd.DataFrame({"Date": rng})
    d["Year"] = d.Date.dt.year
    d["Quarter"] = "Q" + d.Date.dt.quarter.astype(str)
    d["MonthNumber"] = d.Date.dt.month
    d["Month"] = d.Date.dt.strftime("%b")
    d["YearMonth"] = d.Date.dt.strftime("%Y-%m")
    d["YearQuarter"] = d.Year.astype(str) + " " + d.Quarter
    d["Date"] = d.Date.dt.date
    return d


def check(tables: dict[str, pd.DataFrame]) -> None:
    keys = {"DimProduct": "ProductID", "DimProducer": "ProducerID", "DimReceiver": "ReceiverID",
            "FactProduction": "BatchID", "FactTransfer": "ItemID", "DimDate": "Date"}
    for name, key in keys.items():
        assert tables[name][key].is_unique, f"{name}.{key} is not unique"
        assert tables[name][key].notna().all(), f"{name}.{key} has blanks"

    fks = [("FactProduction", "ProducerID", "DimProducer"), ("FactProduction", "ProductID", "DimProduct"),
           ("FactTransfer", "SenderID", "DimProducer"), ("FactTransfer", "ReceiverID", "DimReceiver"),
           ("FactTransfer", "ProductID", "DimProduct"), ("FactTransfer", "BatchID", "FactProduction")]
    for fact, col, dim in fks:
        ref = keys[dim] if dim != "FactProduction" else "BatchID"
        missing = ~tables[fact][col].isin(tables[dim][ref])
        assert not missing.any(), f"{fact}.{col}: {missing.sum()} rows with no match in {dim}"

    p, t = tables["FactProduction"], tables["FactTransfer"]
    assert (p.QuantityKg > 0).all() and (p.ShelfLifeDays > 0).all()
    assert t.DiscountRate.between(0, 1).all()
    assert (t.TransferDate >= t.ProductionDate).all(), "transfer before production"
    expired = t.RemainingShelfLifeDays < 0
    assert t.loc[expired, "TransferType"].eq("Waste Disposal").all(), "expired food shipped to consumers"


def main() -> None:
    raw = load()
    products = build_products(raw["D_PRODUCTS"])
    producers = build_producers(raw["D_AGENTS"])
    receivers = build_receivers(raw["D_AGENTS"])
    production = build_production(raw["F_PRODUCTIONS"])
    transfers = build_transfers(raw["F_TRANSFERS"], production, producers)
    dates = build_dates(production.ProductionDate, transfers.TransferDate)

    tables = {"DimDate": dates, "DimProduct": products, "DimProducer": producers, "DimReceiver": receivers,
              "FactProduction": production, "FactTransfer": transfers}
    check(tables)

    OUT.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUT / "star_schema.xlsx") as xl:
        for name, df in tables.items():
            df.to_csv(OUT / f"{name}.csv", index=False)
            df.to_excel(xl, sheet_name=name, index=False)
    for name, df in tables.items():
        print(f"{name:15} {len(df):6,} rows")
    print(f"Producers without a reported capacity: {producers.CapacityTonsPerYear.isna().sum()}")
    print("Producer size bands:", producers.ProducerSize.value_counts().to_dict())


if __name__ == "__main__":
    main()
