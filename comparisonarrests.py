"""Create monthly and YTD arrest-flag aggregates from the CPD incident export.

Run AFTER postprocessing.py in the same workflow, before committing outputs.
An arrest count here is a reported incident record with ArrestSort == 1,
not a count of people or arrest events. Rates are percentages (0–100).
"""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd

START = pd.Timestamp("2018-01-01")
TOTAL = "Reported Incidents"
ARREST_TOTAL = "Incidents with Arrest"
RATE = "Arrest Rate"
DATE_COLS = ["year", "month", "month_name", "month_date"]
AREA = "CommunityArea"
SUMMARY_FLAGS = {
    "Gun-Related Incidents": ("GunRelated", 1),
    "Violent Incidents": ("IndexOffenseSort", 1),
    "Property Incidents": ("IndexOffenseSort", 2),
}
FILES = (
    "arrest_monthly.csv",
    "arrest_monthly_citywide_rates.csv",
    "arrest_monthly_features.csv",
    "arrest_monthly_citywide.csv",
    "arrest_ytd_comparison.csv",
)


def cutoff(as_of=None):
    today = (pd.Timestamp(as_of) if as_of else
             pd.Timestamp.now(tz="America/Chicago").tz_localize(None))
    return (today.normalize() - pd.Timedelta(days=7)).replace(day=1)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_reference(path, area=False):
    df = pd.read_csv(path, dtype={"month_date": str})
    keys = ["month_date", AREA] if area else ["month_date"]
    require(set(DATE_COLS + keys + [TOTAL]).issubset(df.columns),
            f"Missing required columns in {path}")
    metrics = [c for c in df.columns if c not in DATE_COLS + [AREA]]
    require(not df.duplicated(keys).any(), f"Duplicate monthly rows in {path}")
    for col in metrics:
        v = pd.to_numeric(df[col], errors="coerce")
        require(v.notna().all() and (v >= 0).all() and (v % 1 == 0).all(),
                f"Invalid count in {path}: {col}")
        df[col] = v.astype("int64")
    return df.set_index(keys)[metrics].sort_index()


def date_columns(indexed):
    df = indexed.reset_index()
    date = pd.to_datetime(df["month_date"], format="%Y-%m-%d")
    df["year"] = date.dt.year
    df["month"] = date.dt.month
    df["month_name"] = date.dt.month_name()
    return df


def add_rate(df, n="Reported Incidents", a=ARREST_TOTAL):
    df[RATE] = 100 * df[a].div(df[n].where(df[n] > 0))
    return df


def long_table(denom, arrests, area=False):
    keys = ["month_date", AREA] if area else ["month_date"]
    n = denom.rename_axis(columns="OffenseDescription").stack().rename(TOTAL)
    a = arrests.rename_axis(columns="OffenseDescription").stack().rename(ARREST_TOTAL)
    df = pd.concat([n, a], axis=1)
    # Sparse like the original detailed monthly export: no incidents = no row.
    df = df.loc[df[TOTAL] > 0]
    df = add_rate(date_columns(df))
    return df[DATE_COLS + ([AREA] if area else []) +
              ["OffenseDescription", TOTAL, ARREST_TOTAL, RATE]]


def aggregate(data_dir, as_of=None):
    local_ref = read_reference(data_dir / "incident_monthly_features.csv", area=True)
    city_ref = read_reference(data_dir / "incident_monthly_citywide.csv")
    metrics = list(city_ref.columns)
    require(set(metrics) == set(local_ref.columns),
            "Incident reference files have different metric columns.")
    local_ref = local_ref[metrics]
    require(ARREST_TOTAL not in metrics, "Arrest total conflicts with an offense name.")
    end = cutoff(as_of)
    end_str = end.strftime("%Y-%m-%d")
    require(len(city_ref) > 0 and city_ref.index.max() < end_str,
            "The incident exports include incomplete months or are empty.")
    require(city_ref.index.min() >= START.strftime("%Y-%m-%d"),
            "Incident exports include data before 2018.")
    summary = {k: v for k, v in SUMMARY_FLAGS.items() if k in metrics}
    offenses = [c for c in metrics if c != TOTAL and c not in summary]

    path = data_dir / "incident.csv"
    header = pd.read_csv(path, nrows=0).columns
    # The postprocessed export retains ArrestSort; also accept raw/label flags.
    arrest_col = next((c for c in ("ArrestSort", "arrest", "Arrest") if c in header), None)
    require(arrest_col is not None, "No ArrestSort, arrest or Arrest field in incident.csv.")
    usecols = list(dict.fromkeys(["inc_data_read", AREA, "OffenseDescription",
                                  arrest_col] + [v[0] for v in summary.values()]))
    require(set(usecols).issubset(header),
            f"Missing incident columns: {sorted(set(usecols) - set(header))}")
    keys = ["month_date", AREA]
    chunks = []
    totals = []
    for raw in pd.read_csv(path, usecols=usecols, chunksize=250_000, low_memory=False):
        date = pd.to_datetime(raw["inc_data_read"], errors="coerce")
        require(date.notna().all(), "Invalid incident date in incident.csv.")
        keep = (date >= START) & (date < end)
        df = raw.loc[keep].copy()
        if df.empty:
            continue
        df["month_date"] = date.loc[keep].dt.strftime("%Y-%m-01")
        area = pd.to_numeric(df[AREA], errors="coerce").fillna(0)
        require(((area >= 0) & (area <= 77) & (area % 1 == 0)).all(),
                "Invalid community area code.")
        df[AREA] = area.astype(int)
        df["OffenseDescription"] = (df["OffenseDescription"].fillna("Unknown")
                                    .astype(str).str.strip().replace("", "Unknown"))
        unexpected = set(df["OffenseDescription"].unique()) - set(offenses)
        require(not unexpected, f"Offenses absent from incident exports: {sorted(unexpected)}")
        normalized = df[arrest_col].astype("string").str.strip().str.lower()
        flag = normalized.map({"true": 1, "false": 0, "1": 1, "0": 0,
                               "1.0": 1, "0.0": 0, "arrest": 1, "no arrest": 0})
        require(flag.notna().all(),
                f"{int(flag.isna().sum())} missing/invalid arrest flags; "
                "refusing to treat unknown status as no arrest.")
        df["_arrest"] = flag.astype("int64")
        df["_n"] = 1
        grouped = df.groupby(keys + ["OffenseDescription"])[["_n", "_arrest"]].sum()
        chunks.append(grouped)
        group = df.groupby(keys)[["_n", "_arrest"]].sum()
        group.columns = pd.MultiIndex.from_product([[TOTAL], ["_n", "_arrest"]])
        for name, (col, code) in summary.items():
            mask = pd.to_numeric(df[col], errors="coerce").eq(code)
            sub = df.loc[mask].groupby(keys)[["_n", "_arrest"]].sum()
            sub.columns = pd.MultiIndex.from_product([[name], ["_n", "_arrest"]])
            group = group.join(sub, how="left")
        totals.append(group.fillna(0))
    require(bool(chunks), "No eligible incident records.")
    detail = pd.concat(chunks).groupby(level=[0, 1, 2]).sum()
    overall = pd.concat(totals).groupby(level=[0, 1]).sum()
    def wide(field):
        offense = detail[field].unstack(fill_value=0)
        base = overall.xs(field, axis=1, level=1)
        return (base.join(offense, how="left").reindex(columns=metrics, fill_value=0)
                .fillna(0).astype("int64").sort_index())
    denom = wide("_n")
    arrests = wide("_arrest")
    # Exact match to the existing incident exports (incl. area 0 / Unknown).
    require(denom.index.equals(local_ref.index),
            "Community/month rows differ from incident_monthly_features.csv; run both scripts on the same snapshot.")
    require(denom.equals(local_ref),
            "Community incident denominators differ from existing incident exports; check offense/summary definitions.")
    city_denom = denom.groupby(level="month_date").sum().sort_index()
    city_arrests = arrests.groupby(level="month_date").sum().sort_index()
    require(city_denom.equals(city_ref[metrics]),
            "Citywide incident denominators do not reconcile with the incident export.")
    require((arrests <= denom).all().all(), "Arrest count exceeds incident count.")
    require((arrests[offenses].sum(axis=1) == arrests[TOTAL]).all(),
            "Individual offense arrest counts do not sum to the overall arrest count.")

    def count_export(rows, area=False):
        df = date_columns(rows.rename(columns={TOTAL: ARREST_TOTAL}))
        return df[DATE_COLS + ([AREA] if area else []) +
                  [ARREST_TOTAL] + [c for c in metrics if c != TOTAL]]

    # YTD uses the same calendar months in each year, and ratios of totals.
    latest = pd.Timestamp(city_ref.index.max())
    year, month = latest.year, latest.month
    dates = set(city_ref.index)
    def ytd_pair(n, a, y, area):
        needed = [f"{y}-{m:02d}-01" for m in range(1, month + 1)]
        idx = pd.Index(range(78), name=AREA) if area else pd.Index(["Citywide"], name="Geography")
        if not set(needed).issubset(dates):
            return pd.DataFrame(np.nan, index=idx, columns=metrics), pd.DataFrame(np.nan, index=idx, columns=metrics)
        def period(df):
            subset = df.loc[df.index.get_level_values("month_date").isin(needed)]
            if area:
                return subset.groupby(level=AREA).sum().reindex(idx, fill_value=0)
            return pd.DataFrame([subset.sum()], index=idx)
        return period(n), period(a)
    def comparison(n, a, area):
        current_n, current_a = ytd_pair(n, a, year, area)
        prior_n, prior_a = ytd_pair(n, a, year - 1, area)
        def stack(df):
            # Explicit reshape preserves rows with unavailable periods.
            return df.to_numpy().ravel()
        df = pd.DataFrame({
            "Geography": "Community Area" if area else "Citywide",
            AREA: np.repeat(current_n.index.to_numpy(), len(metrics)) if area else "",
            "OffenseDescription": np.tile(metrics, len(current_n)),
            "CurrentYear": year, "PriorYear": year - 1, "ThroughMonth": month,
            "CurrentYTDIncidents": stack(current_n),
            "PriorYTDIncidents": stack(prior_n),
            "CurrentYTD": stack(current_a),
            "PriorYTD": stack(prior_a),
        })
        df["NumericChange"] = df.CurrentYTD - df.PriorYTD
        df["PercentChange"] = 100 * df.NumericChange.div(df.PriorYTD.where(df.PriorYTD > 0))
        df["CurrentArrestRate"] = 100 * df.CurrentYTD.div(df.CurrentYTDIncidents.where(df.CurrentYTDIncidents > 0))
        df["PriorArrestRate"] = 100 * df.PriorYTD.div(df.PriorYTDIncidents.where(df.PriorYTDIncidents > 0))
        df["RateChangePP"] = df.CurrentArrestRate - df.PriorArrestRate
        # Same low-count eligibility used by the incident dashboard offense chart.
        df["IncludeInOffenseComparison"] = (
            df.OffenseDescription.isin(offenses) &
            df.OffenseDescription.str.lower().ne("unknown") &
            df.CurrentYTD.ge(2 * month) & df.PriorYTD.ge(2 * month)
        )
        return df

    outputs = {
        FILES[0]: long_table(denom, arrests, area=True),
        FILES[1]: long_table(city_denom, city_arrests),
        FILES[2]: count_export(arrests, area=True),
        FILES[3]: count_export(city_arrests),
        FILES[4]: pd.concat([comparison(city_denom, city_arrests, False),
                             comparison(denom, arrests, True)], ignore_index=True),
    }
    # Validate before publishing; replace each output only after all writes finish.
    for name, frame in outputs.items():
        require(not frame.empty, f"Empty output: {name}")
        frame.to_csv(data_dir / (name + ".tmp"), index=False,
                     encoding="utf-8", float_format="%.8f")
    for name in outputs:
        (data_dir / (name + ".tmp")).replace(data_dir / name)
        print(f"Saved {name}: {len(outputs[name]):,} rows")
    n, a = int(city_denom[TOTAL].sum()), int(city_arrests[TOTAL].sum())
    print(f"Latest completed month: {latest:%B %Y}")
    print(f"Incidents: {n:,}; incidents with arrest: {a:,}; arrest rate: {100*a/n:.2f}%")
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--as-of", help="Override Chicago reporting date (YYYY-MM-DD), for tests.")
    args = parser.parse_args()
    aggregate(args.data_dir, args.as_of)
