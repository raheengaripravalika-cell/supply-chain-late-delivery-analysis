"""
Supply Chain Late-Delivery Root-Cause Analysis (DataCo dataset).

What this script does, step by step:
1. Loads the raw DataCo CSV (180,519 order lines, 53 columns).
2. Cleans it: parses dates, checks duplicates, drops personal-data
   columns (names, email, password, street) and duplicate columns.
3. Adds two calculated columns: Delay Days and Late Flag.
   (In Excel Power Query these are "custom columns" — see README.)
4. Loads the cleaned table into SQLite and runs the SQL files in sql/.
5. Saves result tables to outputs/, charts to charts/ (PNG + SVG),
   and an Excel workbook with a KPI dashboard sheet.

Usage:
    python3 analysis.py --data-dir data/raw

Download the data first (see data/README.md). The raw CSV is not
committed to GitHub because it is large.
"""

import argparse
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path(__file__).resolve().parent
BLUE, TEAL, ORANGE, GREY = "#1F4E79", "#2A9D8F", "#E76F51", "#8D99AE"
plt.rcParams.update({"figure.dpi": 150, "axes.titlesize": 12,
                     "axes.labelsize": 10, "xtick.labelsize": 9,
                     "ytick.labelsize": 9})

# Personal data we never need for delivery analysis -> drop immediately
PII_COLS = ["Customer Email", "Customer Fname", "Customer Lname",
            "Customer Password", "Customer Street"]
# Exact duplicate columns found during exploration -> keep one copy
DUPLICATE_COLS = ["Order Profit Per Order", "Order Item Total",
                  "Order Customer Id", "Order Item Cardprod Id",
                  "Product Category Id", "Order Item Product Price"]


def load_and_clean(data_dir: Path) -> pd.DataFrame:
    path = data_dir / "DataCoSupplyChainDataset.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}. See data/README.md.")
    df = pd.read_csv(path, encoding="latin-1")
    print(f"Raw: {len(df):,} rows x {len(df.columns)} columns")
    print(f"Exact duplicate rows: {df.duplicated().sum()}")
    df = df.drop(columns=[c for c in PII_COLS + DUPLICATE_COLS if c in df.columns])
    df["order_date"] = pd.to_datetime(df["order date (DateOrders)"])
    df["shipping_date"] = pd.to_datetime(df["shipping date (DateOrders)"])
    # Calculated columns (Power Query custom-column equivalents)
    df["delay_days"] = (df["Days for shipping (real)"]
                        - df["Days for shipment (scheduled)"])
    df["late_flag"] = (df["Delivery Status"] == "Late delivery").astype(int)
    df["is_cancelled"] = (df["Delivery Status"] == "Shipping canceled").astype(int)
    return df


def save_chart(fig, name):
    fig.tight_layout()
    fig.savefig(BASE / "charts" / f"{name}.png")
    fig.savefig(BASE / "charts" / f"{name}.svg")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    args = ap.parse_args()
    df = load_and_clean(Path(args.data_dir))
    active = df[df["is_cancelled"] == 0].copy()
    print(f"Cancelled lines excluded from late rate: {df['is_cancelled'].sum():,}")
    print(f"Active lines analysed: {len(active):,} | late: {active['late_flag'].mean()*100:.2f}%")

    # --- SQL layer (SQLite) ---
    conn = sqlite3.connect(":memory:")
    cols = {"Shipping Mode": "shipping_mode", "Order Region": "order_region",
            "Market": "market", "Category Name": "category_name",
            "Delivery Status": "delivery_status", "Sales": "sales",
            "Order Id": "order_id"}
    sql_df = active.rename(columns=cols)[
        list(cols.values()) + ["delay_days", "late_flag", "order_date"]]
    sql_df["order_month"] = sql_df["order_date"].dt.to_period("M").astype(str)
    sql_df.drop(columns=["order_date"]).to_sql("shipments", conn, index=False)

    (BASE / "outputs").mkdir(exist_ok=True)
    (BASE / "charts").mkdir(exist_ok=True)
    results = {}
    for sql_file in sorted((BASE / "sql").glob("*.sql")):
        query = sql_file.read_text()
        # one result per file: run the last SELECT in the file set by name
        results[sql_file.stem] = pd.read_sql(query, conn)
        out = BASE / "outputs" / f"{sql_file.stem}.csv"
        results[sql_file.stem].to_csv(out, index=False)
        print(f"Saved outputs/{out.name} ({len(results[sql_file.stem])} rows)")

    by_mode = results["01_late_rate_by_shipping_mode"]
    by_region = results["02_late_rate_by_region_market"]
    by_cat = results["03_late_rate_by_category_month"]

    # --- Charts ---
    fig, ax = plt.subplots(figsize=(7, 4))
    d = by_mode.sort_values("late_pct")
    ax.barh(d["shipping_mode"], d["late_pct"], color=[ORANGE if v > 70 else BLUE for v in d["late_pct"]])
    for i, v in enumerate(d["late_pct"]):
        ax.text(v + 1, i, f"{v:.1f}%", va="center")
    ax.set_xlabel("Late order lines (%)"); ax.set_xlim(0, 112)
    ax.set_title("Late delivery rate by shipping mode")
    save_chart(fig, "01_late_by_shipping_mode")

    fig, ax = plt.subplots(figsize=(7, 4))
    late = active[active["late_flag"] == 1]["delay_days"]
    counts = late.value_counts().sort_index()
    ax.bar(counts.index.astype(str), counts.values, color=TEAL)
    ax.set_xlabel("Delay (days beyond schedule)"); ax.set_ylabel("Late order lines")
    ax.set_title("How late are late deliveries?")
    save_chart(fig, "02_delay_distribution")

    fig, ax = plt.subplots(figsize=(7, 4))
    d = by_region[by_region["level"] == "market"].sort_values("late_pct")
    ax.barh(d["segment"], d["late_pct"], color=GREY)
    ax.set_xlim(50, 62); ax.set_xlabel("Late order lines (%) — axis starts at 50%")
    ax.set_title("Late rate barely differs by market")
    save_chart(fig, "03_late_by_market")

    fig, ax = plt.subplots(figsize=(8, 4))
    d = by_cat[by_cat["level"] == "month"].copy()
    d["order_month"] = pd.to_datetime(d["segment"])
    d = d.sort_values("order_month")
    ax.plot(d["order_month"], d["late_pct"], color=BLUE, marker="o", ms=3)
    ax.axhline(active["late_flag"].mean() * 100, color=ORANGE, ls="--", label="Overall average")
    ax.set_ylabel("Late order lines (%)"); ax.legend()
    ax.set_title("Monthly late-delivery rate")
    save_chart(fig, "04_monthly_late_trend")
    print("Saved 4 charts in charts/ (PNG + SVG)")

    # --- Excel workbook (dashboard + data dictionary) ---
    build_workbook(df, active, by_mode, by_region, by_cat)
    print("Saved supply_chain_late_delivery_dashboard.xlsx")


def build_workbook(df, active, by_mode, by_region, by_cat):
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active; ws.title = "Dashboard"
    title = Font(size=14, bold=True, color="1F4E79")
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F4E79")
    ws["A1"] = "Supply Chain Late-Delivery Dashboard (DataCo)"; ws["A1"].font = title
    kpis = [
        ("Order lines analysed (excl. cancelled)", f"{len(active):,}"),
        ("Cancelled lines (excluded, shown separately)", f"{df['is_cancelled'].sum():,}"),
        ("Late order lines", f"{active['late_flag'].sum():,}"),
        ("Late rate", f"{active['late_flag'].mean()*100:.2f}%"),
        ("On-time or early rate", f"{(1-active['late_flag'].mean())*100:.2f}%"),
        ("Median delay when late (days)",
         f"{active.loc[active.late_flag==1,'delay_days'].median():.0f}"),
        ("Sales on late lines ($)", f"{active.loc[active.late_flag==1,'Sales'].sum():,.0f}"),
    ]
    ws["A3"] = "KPI"; ws["B3"] = "Value"
    for c in ("A3", "B3"): ws[c].font = head; ws[c].fill = fill
    for i, (k, v) in enumerate(kpis, start=4):
        ws.cell(row=i, column=1, value=k); ws.cell(row=i, column=2, value=v)

    def table(start_row, heading, frame, cols):
        ws.cell(row=start_row, column=1, value=heading).font = Font(bold=True, color="1F4E79")
        for j, c in enumerate(cols, start=1):
            cell = ws.cell(row=start_row + 1, column=j, value=c)
            cell.font = head; cell.fill = fill
        for i, (_, row) in enumerate(frame.iterrows(), start=start_row + 2):
            for j, c in enumerate(cols, start=1):
                ws.cell(row=i, column=j, value=row[c])
        return start_row + 2 + len(frame)

    r = table(12, "Late rate by shipping mode", by_mode,
              ["shipping_mode", "order_lines", "late_lines", "late_pct", "avg_delay_days"])
    # conditional formatting: highlight late_pct above 70%
    ws.conditional_formatting.add(f"D14:D{r-1}",
        CellIsRule(operator="greaterThan", formula=["70"],
                   fill=PatternFill("solid", fgColor="F4CCCC")))
    r = table(r + 1, "Late rate by market",
              by_region[by_region["level"] == "market"],
              ["segment", "order_lines", "late_pct"])
    top_cat = (by_cat[by_cat["level"] == "category"]
               .sort_values("order_lines", ascending=False).head(10))
    r = table(r + 1, "Late rate by category (top 10 by volume)", top_cat,
              ["segment", "order_lines", "late_pct"])
    for col, w in zip("ABCDE", [46, 18, 16, 14, 16]):
        ws.column_dimensions[col].width = w

    dd = wb.create_sheet("Data Dictionary")
    dd.append(["Column", "Meaning"])
    for c in dd[1]: c.font = head; c.fill = fill
    dictionary = [
        ("Delivery Status", "Late delivery / Shipping on time / Advance shipping / Shipping canceled"),
        ("delay_days", "Days for shipping (real) minus Days for shipment (scheduled)"),
        ("late_flag", "1 if Delivery Status is Late delivery, else 0"),
        ("is_cancelled", "1 if Delivery Status is Shipping canceled; excluded from late rate"),
        ("Shipping Mode", "Standard / Second / First Class, Same Day"),
        ("Sales", "Sales value of the order line"),
        ("Order Id", "Order identifier; one order has multiple order lines (rows)"),
    ]
    for row in dictionary: dd.append(list(row))
    dd.column_dimensions["A"].width = 24; dd.column_dimensions["B"].width = 80
    wb.save(BASE / "supply_chain_late_delivery_dashboard.xlsx")


if __name__ == "__main__":
    main()
