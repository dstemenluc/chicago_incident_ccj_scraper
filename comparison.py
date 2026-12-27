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

# ============================================================
# DEFINE MONTHLY COMPARISON PERIODS
# ============================================================

# Most recent completed month
latest_month_date = latest_date.to_period('M').to_timestamp()

# Previous month
previous_month_date = (
    latest_month_date - pd.DateOffset(months=1)
)

# Same month in previous year
prior_year_month_date = (
    latest_month_date - pd.DateOffset(years=1)
)

# Select records for each comparison period
latest_month_df = df.loc[
    df['month_date'] == latest_month_date
]

previous_month_df = df.loc[
    df['month_date'] == previous_month_date
]

prior_year_month_df = df.loc[
    df['month_date'] == prior_year_month_date
]

# Validate monthly comparison periods
for period_name, period_df in [
    ('Latest month', latest_month_df),
    ('Previous month', previous_month_df),
    ('Same month prior year', prior_year_month_df)
]:
    if len(period_df) != 1:
        raise ValueError(
            f"Expected one record for {period_name}"
        )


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
# CALCULATE MONTHLY AND YTD COMPARISONS
# ============================================================

def calculate_percent_change(current, previous):

    if previous == 0:
        return None

    return ((current - previous) / previous) * 100


results = []

for offense in offense_columns:

    # --------------------------------------------------------
    # MONTHLY COUNTS
    # --------------------------------------------------------

    latest_month_count = int(
        latest_month_df[offense].sum()
    )

    previous_month_count = int(
        previous_month_df[offense].sum()
    )

    prior_year_month_count = int(
        prior_year_month_df[offense].sum()
    )

    # Month-over-month change
    mom_numeric_change = (
        latest_month_count - previous_month_count
    )

    mom_percent_change = calculate_percent_change(
        latest_month_count,
        previous_month_count
    )

    # Same-month annual change
    yoy_numeric_change = (
        latest_month_count - prior_year_month_count
    )

    yoy_percent_change = calculate_percent_change(
        latest_month_count,
        prior_year_month_count
    )

    # --------------------------------------------------------
    # YEAR-TO-DATE COUNTS
    # --------------------------------------------------------

    current_count = int(current_ytd[offense].sum())
    prior_count = int(prior_ytd[offense].sum())

    numeric_change = current_count - prior_count

    percent_change = calculate_percent_change(
        current_count,
        prior_count
    )

    # --------------------------------------------------------
    # STORE RESULTS
    # --------------------------------------------------------

    results.append({

        'OffenseDescription': offense,

        'CurrentYear': current_year,
        'PriorYear': prior_year,
        'ThroughMonth': current_month,
        'ThroughMonthName': month_name,

        # Monthly comparisons
        'LatestMonthCount': latest_month_count,
        'PreviousMonthCount': previous_month_count,
        'PriorYearMonthCount': prior_year_month_count,

        'MoMNumericChange': mom_numeric_change,
        'MoMPercentChange': mom_percent_change,

        'YoYNumericChange': yoy_numeric_change,
        'YoYPercentChange': yoy_percent_change,

        # YTD comparisons
        'Prior YTD': prior_count,
        'Current YTD': current_count,
        'Numeric Change': numeric_change,
        'Percent Change': percent_change

    })

comparison_df = pd.DataFrame(results)


# ============================================================
# EXCLUDE LOW-FREQUENCY OFFENSES FROM COMPARISON TABLE
# ============================================================

MIN_INCIDENTS_PER_MONTH = 2

min_ytd_incidents = MIN_INCIDENTS_PER_MONTH * current_month

# Always retain overall and gun-related incident counts
protected_categories = [
    'Reported Incidents',
    'Gun-Related Incidents',
    'Violent Incidents'
]

original_category_count = len(comparison_df)

# Retain offenses meeting the minimum threshold in both years
# Retain offenses meeting the minimum threshold in both years
# Exclude Unknown offenses from the comparison table

comparison_df = comparison_df.loc[
    (comparison_df['OffenseDescription'] != 'Unknown')
    &
    (
        comparison_df['OffenseDescription'].isin(protected_categories)
        |
        (
            (comparison_df['Current YTD'] >= min_ytd_incidents)
            &
            (comparison_df['Prior YTD'] >= min_ytd_incidents)
        )
    )
].copy().reset_index(drop=True)

print(f"Minimum YTD incident threshold: {min_ytd_incidents}")
print(f"Original offense categories: {original_category_count}")
print(f"Retained offense categories: {len(comparison_df)}")
print(
    f"Excluded offense categories: "
    f"{original_category_count - len(comparison_df)}"
)

# ============================================================
# FORMAT COLOR-CODED PERCENTAGE CHANGES
# ============================================================

def format_change(current, previous):

    # No change
    if current == previous:

        return (
            '<b style="color:#6B7280; '
            'background-color:#F3F4F6; '
            'padding:2px 5px; border-radius:3px;">'
            'no change</b>'
        )

    # Previous count was zero
    if previous == 0:

        return (
            '<b>an increase</b>'
        )

    change = ((current - previous) / previous) * 100

    # Increase
    if change > 0:

        return (
            f'a <b style="color:#B91C1C; '
            f'background-color:#FEE2E2; '
            f'padding:2px 5px; border-radius:3px;">'
            f'{abs(change):.1f}% increase</b>'
        )

    # Decrease
    else:

        return (
            f'a <b style="color:#15803D; '
            f'background-color:#DCFCE7; '
            f'padding:2px 5px; border-radius:3px;">'
            f'{abs(change):.1f}% decrease</b>'
        )


# ============================================================
# GENERATE OFFENSE LABEL
# ============================================================

def get_offense_label(offense):

    if offense == 'Reported Incidents':

        return 'reported incidents'

    elif offense == 'Gun-Related Incidents':

        return 'gun-related incidents'

    elif offense == 'Violent Incidents':
    
            return 'reported violent incidents'

    else:

        return f'reported incidents of {offense.lower()}'

   # ============================================================
# GENERATE MONTHLY CHART DESCRIPTION
# ============================================================

def generate_monthly_description(row):

    label = get_offense_label(
        row['OffenseDescription']
    )

    latest_count = row['LatestMonthCount']
    previous_count = row['PreviousMonthCount']
    prior_year_month_count = row['PriorYearMonthCount']

    mom_change = format_change(
        latest_count,
        previous_count
    )

    yoy_change = format_change(
        latest_count,
        prior_year_month_count
    )

    return (
        f'In {month_name} {current_year}, Chicago recorded '
        f'<b>{latest_count:,}</b> {label}, '
        f'{mom_change} from the previous month and '
        f'{yoy_change} from {month_name} {prior_year}.'
    )
    # ============================================================
# GENERATE YTD CHART DESCRIPTION
# ============================================================

def generate_ytd_description(row):

    label = get_offense_label(
        row['OffenseDescription']
    )

    current = row['Current YTD']
    prior = row['Prior YTD']

    ytd_change = format_change(current, prior)

    if current_month == 1:

        period = f'January {current_year}'

    else:

        period = (
            f'January through {month_name} {current_year}'
        )

    return (
        f'From {period}, Chicago recorded '
        f'<b>{current:,}</b> {label}, '
        f'{ytd_change} compared to the same period '
        f'in {prior_year}.'
    )

# ============================================================
# APPLY DESCRIPTION FUNCTIONS
# ============================================================

comparison_df['MonthlyDescription'] = comparison_df.apply(
    generate_monthly_description,
    axis=1
)

comparison_df['YTDDescription'] = comparison_df.apply(
    generate_ytd_description,
    axis=1
)

# Retain combined description for existing charts
comparison_df['Description'] = (
    comparison_df['MonthlyDescription']
    + '<br><br>'
    + comparison_df['YTDDescription']
)

# ============================================================
# VALIDATE GENERATED DESCRIPTIONS
# ============================================================

description_columns = [
    'MonthlyDescription',
    'YTDDescription',
    'Description'
]

for col in description_columns:

    assert col in comparison_df.columns, (
        f"{col} column is missing"
    )

    assert comparison_df[col].notna().all(), (
        f"Missing values in {col}"
    )

    assert comparison_df[col].str.strip().ne('').all(), (
        f"Empty values in {col}"
    )

print("All description validation checks passed.")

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
    comparison_df[[
        'OffenseDescription',
        'LatestMonthCount',
        'PreviousMonthCount',
        'MoMPercentChange',
        'PriorYearMonthCount',
        'YoYPercentChange',
        'Current YTD',
        'Prior YTD',
        'Percent Change'
    ]].to_string(index=False)
)