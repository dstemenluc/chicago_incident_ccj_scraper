import pandas as pd
import os
import requests

# ============================================================
# SETTINGS
# ============================================================

DATA_FILE = 'data/incident_ytd_comparison.csv'

# Map offense descriptions to existing Datawrapper chart IDs
MONTHLY_CHART_MAP = {
    'Reported Incidents': 'ExdV1',
    'Gun-Related Incidents': 'MK8rA',
    'Violent Incidents': 'tJNzS',
    'Murder - 1st Degree': 'Kv3V5',
    'Armed Robbery': 'kU1dw',
    'Burglary': '9AUFG',
    'Motor Vehicle Theft': 'Kki40',
    'Retail Theft': 'yaF7N',
    'Aggravated Assault': 'aUqhT'
}

YTD_CHART_MAP = {
    'Reported Incidents': '70XR3'
#    'Murder - 1st Degree': 'XXXXX',
#    'Armed Robbery': 'XXXXX',
#    'Burglary': 'XXXXX',
#    'Gun-Related Incidents': 'XXXXX',
#    'Motor Vehicle Theft': 'XXXXX',
#    'Theft': 'XXXXX'
}


# ============================================================
# IMPORT YTD COMPARISON DATA
# ============================================================

comparison_df = pd.read_csv(DATA_FILE)

print("YTD comparison data loaded.")
print("Number of offense categories:", len(comparison_df))

# ============================================================
# DATAWRAPPER API
# ============================================================

API_KEY = os.environ.get('DATAWRAPPER_API')

if not API_KEY:
    raise ValueError(
        "DATAWRAPPER_API secret is missing or empty."
    )

headers = {
    'Authorization': f'Bearer {API_KEY}',
    'Content-Type': 'application/json'
}

# ============================================================
# UPDATE AND REPUBLISH EXISTING CHARTS
# ============================================================

# ============================================================
# UPDATE DATAWRAPPER CHARTS
# ============================================================

def update_charts(chart_map, description_column):

    updated_charts = 0

    # Verify description column exists
    if description_column not in comparison_df.columns:

        raise ValueError(
            f"Missing description column: {description_column}"
        )

    for offense, chart_id in chart_map.items():

        if not chart_id or chart_id == 'XXXXX':

            print(f"Skipping {offense}: No chart ID configured.")
            continue

        # Find matching offense
        matching_row = comparison_df.loc[
            comparison_df['OffenseDescription']
            .str.strip()
            .str.casefold()
            == offense.strip().casefold()
        ]

        if len(matching_row) != 1:

            raise ValueError(
                f"Expected exactly one comparison row for {offense}"
            )

        description = matching_row.iloc[0][description_column]

        print("--------------------------------------")
        print("Offense:", offense)
        print("Chart ID:", chart_id)
        print("Description type:", description_column)
        print("Description:", description)

        # Update chart description
        response = requests.patch(
            f'https://api.datawrapper.de/v3/charts/{chart_id}',
            headers=headers,
            json={
                'metadata': {
                    'describe': {
                        'intro': description
                    }
                }
            },
            timeout=60
        )

        response.raise_for_status()

        print("Chart description updated.")

        # Republish chart
        response = requests.post(
            f'https://api.datawrapper.de/v3/charts/{chart_id}/publish',
            headers=headers,
            timeout=120
        )

        response.raise_for_status()

        updated_charts += 1

        print("Chart publishing requested.")

    return updated_charts

# ============================================================
# UPDATE MONTHLY LINE CHARTS
# ============================================================

print("\nUPDATING MONTHLY LINE CHARTS")

monthly_updated = update_charts(
    MONTHLY_CHART_MAP,
    'MonthlyDescription'
)

# ============================================================
# UPDATE YTD BAR CHARTS
# ============================================================

print("\nUPDATING YTD BAR CHARTS")

ytd_updated = update_charts(
    YTD_CHART_MAP,
    'YTDDescription'
)

# ============================================================
# PRINT SUMMARY
# ============================================================

print("--------------------------------------")
print(f"Monthly charts updated: {monthly_updated}")
print(f"YTD charts updated: {ytd_updated}")
print(f"Total charts updated: {monthly_updated + ytd_updated}")