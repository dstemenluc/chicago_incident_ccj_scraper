import pandas as pd
import os
import requests

# ============================================================
# SETTINGS
# ============================================================

DATA_FILE = 'data/incident_ytd_comparison.csv'

# Map offense descriptions to existing Datawrapper chart IDs
CHART_MAP = {
    'Reported Incidents': 'ExdV1',
    'Gun-Related Incidents': 'MK8rA',
    'Murder - 1st Degree': 'Kv3V5',
    'Armed Robbery': 'kU1dw',
    'Burglary': '9AUFG',
    'Motor Vehicle Theft': 'Kki40',
    'Retail Theft': 'yaF7N',
    'Aggravated Assault': 'aUqhT'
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

updated_charts = 0

for offense, chart_id in CHART_MAP.items():

    # Skip charts without a configured ID
    if not chart_id or chart_id == 'XXXXX':
        print(f"Skipping {offense}: No chart ID configured.")
        continue

    matching_row = comparison_df.loc[
        comparison_df['OffenseDescription'] == offense
    ]

    if len(matching_row) != 1:
        raise ValueError(
            f"Expected exactly one comparison row for {offense}"
        )

    description = matching_row.iloc[0]['Description']

    print("--------------------------------------")
    print("Offense:", offense)
    print("Chart ID:", chart_id)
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

    # Republish existing chart
    response = requests.post(
        f'https://api.datawrapper.de/v3/charts/{chart_id}/publish',
        headers=headers,
        timeout=120
    )

    response.raise_for_status()

    updated_charts += 1

    print("Chart publishing requested.")

# ============================================================
# SUMMARY
# ============================================================

print("--------------------------------------")
print(f"Chart updates submitted: {updated_charts}")
print("Datawrapper processing completed.")