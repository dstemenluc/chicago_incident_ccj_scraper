import pandas as pd
import calendar

# ============================================================
# SETTINGS
# ============================================================

DATA_FILE = 'data/incident_monthly_citywide.csv'

# ============================================================
# IMPORT MONTHLY DATA
# ============================================================

df = pd.read_csv(DATA_FILE)

df['month_date'] = pd.to_datetime(
    df['month_date'],
    errors='raise'
)

df['year'] = df['month_date'].dt.year
df['month'] = df['month_date'].dt.month

# Identify latest available completed month
latest_date = df['month_date'].max()

current_year = latest_date.year
current_month = latest_date.month
prior_year = current_year - 1

month_name = calendar.month_name[current_month]

print("Latest available month:", latest_date)
print("Current comparison year:", current_year)
print("Prior comparison year:", prior_year)

# ============================================================
# SELECT EQUIVALENT YTD PERIODS
# ============================================================

current_ytd = df.loc[
    (df['year'] == current_year) &
    (df['month'] <= current_month)
].copy()

prior_ytd = df.loc[
    (df['year'] == prior_year) &
    (df['month'] <= current_month)
].copy()

# Verify that both periods contain the expected months
expected_months = set(range(1, current_month + 1))

for period in [current_ytd, prior_ytd]:

    if (
        set(period['month']) != expected_months
        or len(period) != current_month
    ):
        raise ValueError(
            "Missing or duplicate months in comparison period."
        )

# ============================================================
# IDENTIFY OFFENSE COLUMNS
# ============================================================

date_columns = [
    'year',
    'month',
    'month_name',
    'month_date'
]

offense_columns = [
    col for col in df.columns
    if col not in date_columns
]

# ============================================================
# CALCULATE YTD COMPARISONS
# ============================================================

results = []

for offense in offense_columns:

    current_count = int(current_ytd[offense].sum())
    prior_count = int(prior_ytd[offense].sum())

    numeric_change = current_count - prior_count

    if prior_count > 0:
        percent_change = (
            numeric_change / prior_count
        ) * 100
    else:
        percent_change = None

    results.append({
        'OffenseDescription': offense,
        'CurrentYear': current_year,
        'PriorYear': prior_year,
        'ThroughMonth': current_month,
        'ThroughMonthName': month_name,
        'CurrentYTD': current_count,
        'PriorYTD': prior_count,
        'NumericChange': numeric_change,
        'PercentChange': percent_change
    })

comparison_df = pd.DataFrame(results)

# ============================================================
# GENERATE CHART DESCRIPTIONS
# ============================================================

def generate_description(row):

    offense = row['OffenseDescription']
    current = row['CurrentYTD']
    prior = row['PriorYTD']
    change = row['PercentChange']

    # Generate reporting period
    if current_month == 1:
        period = f"January {current_year}"
    elif current_month == 12:
        period = f"January through December {current_year}"
    else:
        period = (
            f"January through {month_name} {current_year}"
        )

    # Generate offense label
    if offense == 'Reported Incidents':
        label = 'reported incidents'

    elif offense == 'Gun-Related Incidents':
        label = 'gun-related incidents'
    
    else:
        label = f'reported incidents of {offense.lower()}'

    # Generate change statement
        # Generate color-coded change statement
    if current == prior:

        change_text = (
            f'<b style="color:#6B7280;">unchanged</b> '
            f'from the same period in {prior_year}'
        )

    elif prior == 0:

        change_text = (
            f'compared to no reported incidents '
            f'during the same period in {prior_year}'
        )

    elif change > 0:

        change_text = (
            f'a <b style="color:#B91C1C;">'
            f'{abs(change):.1f}% increase</b> '
            f'compared to the same period in {prior_year}'
        )

    else:

        change_text = (
            f'a <b style="color:#15803D;">'
            f'{abs(change):.1f}% decrease</b> '
            f'compared to the same period in {prior_year}'
        )

    description = (
        f"From {period}, Chicago recorded "
        f"<b>{current:,}</b> {label}, "
        f"{change_text}."
    )

    return description


comparison_df['Description'] = comparison_df.apply(
    generate_description,
    axis=1
)

# ============================================================
# EXPORT COMPARISON DATA
# ============================================================

comparison_df.to_csv(
    'data/incident_ytd_comparison.csv',
    index=False,
    encoding='utf-8'
)

print("YTD comparison CSV created.")

print(
    comparison_df[
        [
            'OffenseDescription',
            'CurrentYTD',
            'PriorYTD',
            'NumericChange',
            'PercentChange'
        ]
    ].to_string(index=False)
)