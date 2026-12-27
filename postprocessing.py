import datetime
import pandas as pd
import numpy as np
import geopandas as gpd
from azure.storage.blob import ContainerClient
from io import BytesIO
from dotenv import load_dotenv
import os

# -----------------------------------
# LOCAL SAVE FUNCTION
# -----------------------------------

load_dotenv(".env", override=True)
 
API_KEY = os.getenv("AZURE_BLOB")

print(API_KEY is not None)

import os

print(os.getcwd())
print(os.path.exists(".env"))

# -----------------------------------
# LOCAL SAVE FUNCTION
# -----------------------------------

#API_KEY = os.getenv("AZURE_BLOB")
API_KEY = os.environ['AZURE_BLOB']
print(API_KEY is not None)

# -----------------------------------
# LOCAL SAVE FUNCTION
# -----------------------------------

from azure.storage.blob import ContainerClient

def azure_upload_df(container_url, df, filename, filepath=""):

    if filepath:
        blob_path = filepath.rstrip("/") + "/" + filename
    else:
        blob_path = filename

    container_client = ContainerClient.from_container_url(container_url)

    output = df.to_csv(index=False, encoding="utf-8")

    blob_client = container_client.get_blob_client(blob_path)

    blob_client.upload_blob(
        data=output,
        overwrite=True
    )

    container_client.close()

    print(f"Uploaded {blob_path}")


# -----------------------------------
# INCIDENT DATA FUNCTION
# -----------------------------------

def inc_data_read(start_year = 2018, full_dataset = True, convert_cook_crs = True):
    
    """
    Pulling in City of Chicago Incident data; returns pandas dataframe of incidents.
    start_year: input starting year for requested data
    full_dataset: choose to pull in full dataset or small subset of data
    convert_cook_crs: choose to convert to local espg to match beat data or not 
    """

    if full_dataset == True:
        print("Pulling full dataset")
        limit = 20000000
    else:
        print("Small subset")
        limit = 200
    
    today = datetime.date.today()
    
    current_yr = today.year
    inc_df_list = []
    
    for year in range(start_year, current_yr + 1):
        inc_data_yr = pd.read_csv(
            f'https://data.cityofchicago.org/resource/ijzp-q8t2.csv?$limit={limit}&$where=date%20between%20%27{year}-01-01T00:00:00%27%20and%20%27{year}-12-31T23:59:59%27', storage_options={'verify': False}
        )
        inc_df_list.append(inc_data_yr)
        
    inc_df = pd.concat(inc_df_list, ignore_index=True)

    geometry = gpd.points_from_xy(inc_df.longitude, inc_df.latitude, crs="EPSG:4326")
    inc_gdf = gpd.GeoDataFrame(
    inc_df, geometry=geometry 
     )     

    if convert_cook_crs == True: 
        inc_gdf = inc_gdf.to_crs(epsg=26916) 
        
  
        print(inc_gdf.crs)
        print(inc_gdf.shape)

        return inc_gdf

df = inc_data_read(start_year = 2018, full_dataset = True, convert_cook_crs = True)

df.head()

# -----------------------------------
# DATE CLEANING
# -----------------------------------

df['date'] = pd.to_datetime(df['date'], errors='coerce')

# Ensure that only incidents from 2018 forward are included
df = df.loc[df['date'] >= pd.Timestamp('2018-01-01')].copy()

# Verify the date range
print("Earliest incident:", df['date'].min())
print("Latest incident:", df['date'].max())
print("Total incidents:", len(df))

df['MONTH'] = df['date'].dt.month
df['DAY'] = df['date'].dt.day
df['YEAR'] = df['date'].dt.year

df['date'] = df['date'].dt.date
df['inc_data_read'] = df['date']

df.columns

# -----------------------------------
# LOOKUP TABLE
# -----------------------------------

lookup_path = "data/cpd_offense_lookup.csv"
lookup = pd.read_csv(lookup_path, )

df = df.merge(
    lookup,
    left_on='iucr',
    right_on='IUCR',
    how='left',
    validate='many_to_one'
)

print(lookup.dtypes)


# ============================================================
# IDENTIFY GUN-RELATED INCIDENTS
# ============================================================

df['GunRelated'] = (
    df['Description']
    .str.contains(
        r'\b(?:firearms?|handguns?|guns?)\b',
        case=False,
        na=False,
        regex=True
    )
    .astype(int)
)

# ============================================================
# IDENTIFY VIOLENT INCIDENTS
# ============================================================

df['ViolentOffense'] = (
    pd.to_numeric(df['IndexOffenseSort'], errors='coerce')
    .eq(1)
    .astype(int)
)


# -----------------------------------
# DV FLAGS
# -----------------------------------

df['DomesticSort'] = np.where(
    df['domestic'] == True,
    1,
    np.where(df['domestic'] == False, 0, np.nan)
)

df['Domestic'] = df['domestic'].map({
    True: 'DV Incident',
    False: 'Non-DV Incident'
})

domestic_keywords = [
    'Domestic Battery',
    'Aggravated Domestic Battery'
]

df.loc[
    df['OffenseDescription'].isin(domestic_keywords),
    'DomesticSort'
] = 1

df.loc[
    df['OffenseDescription'].isin(domestic_keywords),
    'Domestic'
] = 'DV Incident'


# -----------------------------------
# Arrest FLAGS
# -----------------------------------

df['ArrestSort'] = df['arrest'].map({
    True: 1,
    False: 0
})

df['Arrest'] = df['arrest'].map({
    True: 'arrest',
    False: 'No arrest'
})


# -----------------------------------
# POLICE DISTRICT FUNCTION
# -----------------------------------

def assign_police_district(beat):

    if beat in [111,112,113,114,121,122,123,124,131,132,133]:
        return 1
    elif beat in [211,212,213,214,215,221,222,223,224,225,231,232,233,234,235]:
        return 2
    elif 311 <= beat <= 334:
        return 3
    elif 411 <= beat <= 434:
        return 4
    elif 511 <= beat <= 533:
        return 5
    elif 611 <= beat <= 634:
        return 6
    elif 711 <= beat <= 735:
        return 7
    elif 811 <= beat <= 835:
        return 8
    elif 911 <= beat <= 935:
        return 9
    elif 1011 <= beat <= 1034:
        return 10
    elif 1111 <= beat <= 1135:
        return 11
    elif 1211 <= beat <= 1235:
        return 12
    elif 1411 <= beat <= 1434:
        return 14
    elif 1511 <= beat <= 1533:
        return 15
    elif 1611 <= beat <= 1655:
        return 16
    elif 1711 <= beat <= 1733:
        return 17
    elif 1811 <= beat <= 1834:
        return 18
    elif 1911 <= beat <= 1935:
        return 19
    elif 2011 <= beat <= 2033:
        return 20
    elif 2211 <= beat <= 2234:
        return 22
    elif 2411 <= beat <= 2433:
        return 24
    elif 2511 <= beat <= 2535:
        return 25

    return np.nan


df['PoliceDistrict'] = df['beat'].apply(
    lambda x: assign_police_district(int(x))
    if pd.notnull(x)
    else np.nan
)

# -----------------------------------
# CASE FLAGS
# -----------------------------------

df['CaseSort'] = 1
df['Case'] = 'All Incidents'

# -----------------------------------
# DROP UNUSED COLUMNS
# -----------------------------------

drop_cols = [
    'id', 'case_number', 'date', 'block', 'primary_type', 'description', 'location_description', 'fbi_code',
    'x_coordinate', 'y_coordinate', 'updated_on', 'latitude', 'longitude', 'location', 'MONTH', 'DAY', 'arrest', 'iucr', 'domestic', 'year'
]
df = df.drop(columns=drop_cols)

# -----------------------------------
# RENAME COLUMNS
# -----------------------------------

col_rename = {
    'district': 'District',
    'ward': 'Ward',
    'community_area': 'CommunityArea'
}

df = df.rename(col_rename, axis=1)

print(df.columns)

# -----------------------------------
# Check API keys
# -----------------------------------

print(API_KEY is not None)
print(API_KEY.startswith("https://"))
print("sig=" in API_KEY)
print("sp=" in API_KEY)

# -----------------------------------
# SAVE LOCALLY
# -----------------------------------

OUTPUT_CSV = "data/incident.csv"

df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
print(f"Saved local file: {OUTPUT_CSV}")

azure_upload_df(
    container_url=API_KEY,
    df=df,
    filename="incident.csv",
    filepath=""
)

# ============================================================
# CREATE MONTHLY AGGREGATED CRIME DATA
# ============================================================

# Select variables needed for aggregation
agg_df = df[
    ['inc_data_read', 'CommunityArea',
     'OffenseDescription', 'CaseSort', 'GunRelated', 'ViolentOffense']
].copy()

# Convert incident date to datetime
agg_df['inc_data_read'] = pd.to_datetime(
    agg_df['inc_data_read'],
    errors='coerce'
)

# Determine cutoff with seven-day reporting buffer
current_month_start = (
    (
        pd.Timestamp.now(tz='America/Chicago')
        .tz_localize(None)
        .normalize()
        - pd.Timedelta(days=7)
    )
    .replace(day=1)
)

# Restrict to January 2018 forward and completed months
agg_df = agg_df.loc[
    (agg_df['inc_data_read'] >= pd.Timestamp('2018-01-01')) &
    (agg_df['inc_data_read'] < current_month_start)
].copy()

# Stop if no eligible records are available
if agg_df.empty:
    raise ValueError("No eligible incidents available for aggregation.")

# Create date variables
agg_df['year'] = agg_df['inc_data_read'].dt.year
agg_df['month'] = agg_df['inc_data_read'].dt.month
agg_df['month_name'] = agg_df['inc_data_read'].dt.month_name()

agg_df['month_date'] = (
    agg_df['inc_data_read']
    .dt.to_period('M')
    .dt.to_timestamp()
)

# Recode missing community areas to 0
agg_df['CommunityArea'] = (
    pd.to_numeric(
        agg_df['CommunityArea'],
        errors='coerce'
    )
    .fillna(0)
    .astype(int)
)

# Clean offense descriptions
agg_df['OffenseDescription'] = (
    agg_df['OffenseDescription']
    .fillna('Unknown')
    .astype(str)
    .str.strip()
    .replace('', 'Unknown')
)

# Create output directory
os.makedirs('data', exist_ok=True)

# Identify all offense categories from the lookup table
# This keeps columns consistent even if an offense has no incidents
offense_categories = sorted(
    set(
        lookup['OffenseDescription']
        .dropna()
        .astype(str)
        .str.strip()
        .replace('', 'Unknown')
    )
    | set(agg_df['OffenseDescription'])
    | {'Unknown'}
)

# Define grouping variables
group_cols = [
    'year',
    'month',
    'month_name',
    'month_date',
    'CommunityArea'
]


# ============================================================
# DATASET 1: MONTHLY COUNTS BY OFFENSE AND COMMUNITY AREA
# ============================================================

monthly_df = (
    agg_df.groupby(
        group_cols + ['OffenseDescription'],
        dropna=False
    )
    .size()
    .reset_index(name='Reported Incidents')
)

# Sort data
monthly_df = monthly_df.sort_values(
    [
        'year',
        'month',
        'CommunityArea',
        'OffenseDescription'
    ]
).reset_index(drop=True)

# Export long-format dataset
monthly_df.to_csv(
    'data/incident_monthly.csv',
    index=False,
    encoding='utf-8',
    date_format='%Y-%m-%d'
)

print("Detailed monthly offense CSV created.")


# ============================================================
# DATASET 2: MONTHLY OFFENSE COLUMNS BY COMMUNITY AREA
# ============================================================

# Pivot offense descriptions into separate columns
monthly_features_df = (
    monthly_df.pivot_table(
        index=group_cols,
        columns='OffenseDescription',
        values='Reported Incidents',
        aggfunc='sum',
        fill_value=0
    )
    .reindex(columns=offense_categories, fill_value=0)
    .reset_index()
)

# Remove pivot table column index name
monthly_features_df.columns.name = None

# Ensure offense counts are integers
monthly_features_df[offense_categories] = (
    monthly_features_df[offense_categories].astype(int)
)

# Calculate total reported incidents
monthly_features_df['Reported Incidents'] = (
    monthly_features_df[offense_categories].sum(axis=1)
)

# ============================================================
# AGGREGATE GUN-RELATED AND VIOLENT INCIDENTS
# ============================================================

additional_monthly_df = (
    agg_df
    .groupby(group_cols, as_index=False)
    .agg({
        'GunRelated': 'sum',
        'ViolentOffense': 'sum'
    })
    .rename(columns={
        'GunRelated': 'Gun-Related Incidents',
        'ViolentOffense': 'Violent Incidents'
    })
)

# Merge additional incident measures
monthly_features_df = monthly_features_df.merge(
    additional_monthly_df,
    on=group_cols,
    how='left',
    validate='one_to_one'
)

# Ensure counts are integers
additional_count_cols = [
    'Gun-Related Incidents',
    'Violent Incidents'
]

monthly_features_df[additional_count_cols] = (
    monthly_features_df[additional_count_cols]
    .fillna(0)
    .astype(int)
)

# Arrange columns
monthly_features_df = monthly_features_df[
    group_cols +
    ['Reported Incidents', 'Gun-Related Incidents', 'Violent Incidents'] +
    offense_categories
]

# Sort data
monthly_features_df = monthly_features_df.sort_values(
    ['year', 'month', 'CommunityArea']
).reset_index(drop=True)

# Export wide-format community area dataset
monthly_features_df.to_csv(
    'data/incident_monthly_features.csv',
    index=False,
    encoding='utf-8',
    date_format='%Y-%m-%d'
)

print("Monthly community area offense CSV created.")


# ============================================================
# DATASET 3: CITYWIDE MONTHLY OFFENSE COUNTS
# ============================================================

# Define citywide grouping variables
citywide_group_cols = [
    'year',
    'month',
    'month_name',
    'month_date'
]

# Define count variables
count_cols = [
    'Reported Incidents',
    'Gun-Related Incidents',
    'Violent Incidents'
] + offense_categories

# Aggregate across all community areas
citywide_monthly_df = (
    monthly_features_df.groupby(
        citywide_group_cols,
        as_index=False
    )[count_cols]
    .sum()
)

# Sort data
citywide_monthly_df = citywide_monthly_df.sort_values(
    ['year', 'month']
).reset_index(drop=True)

# Export citywide monthly dataset
citywide_monthly_df.to_csv(
    'data/incident_monthly_citywide.csv',
    index=False,
    encoding='utf-8',
    date_format='%Y-%m-%d'
)

print("Citywide monthly offense CSV created.")


# ============================================================
# VALIDATE ALL THREE DATASETS
# ============================================================

total_incidents = len(agg_df)

# Check that total incident counts match
assert monthly_df['Reported Incidents'].sum() == total_incidents

assert (
    monthly_features_df['Reported Incidents'].sum()
    == total_incidents
)

assert (
    citywide_monthly_df['Reported Incidents'].sum()
    == total_incidents
)

# Check that individual offense totals match
for offense in offense_categories:

    original_count = (
        agg_df['OffenseDescription'] == offense
    ).sum()

    assert (
        monthly_features_df[offense].sum()
        == original_count
    ), f"Community area aggregation error: {offense}"

    assert (
        citywide_monthly_df[offense].sum()
        == original_count
    ), f"Citywide aggregation error: {offense}"

# ============================================================
# VALIDATE GUN-RELATED INCIDENT COUNTS
# ============================================================

total_gun_incidents = int(agg_df['GunRelated'].sum())

# Validate community area counts
assert (
    monthly_features_df['Gun-Related Incidents'].sum()
    == total_gun_incidents
), "Community area gun-related aggregation error"

# Validate citywide counts
assert (
    citywide_monthly_df['Gun-Related Incidents'].sum()
    == total_gun_incidents
), "Citywide gun-related aggregation error"

# Ensure gun-related incidents do not exceed total incidents
assert (
    monthly_features_df['Gun-Related Incidents']
    <= monthly_features_df['Reported Incidents']
).all()

assert (
    citywide_monthly_df['Gun-Related Incidents']
    <= citywide_monthly_df['Reported Incidents']
).all()

print(f"Total gun-related incidents: {total_gun_incidents:,}")

print(
    f"Percent gun-related: "
    f"{100 * total_gun_incidents / total_incidents:.2f}%"
)

print("Gun-related incident validation checks passed.")

# ============================================================
# VALIDATE VIOLENT INCIDENT COUNTS
# ============================================================

total_violent_incidents = int(
    agg_df['ViolentOffense'].sum()
)

assert (
    monthly_features_df['Violent Incidents'].sum()
    == total_violent_incidents
), "Community area violent incident aggregation error"

assert (
    citywide_monthly_df['Violent Incidents'].sum()
    == total_violent_incidents
), "Citywide violent incident aggregation error"

assert (
    monthly_features_df['Violent Incidents']
    <= monthly_features_df['Reported Incidents']
).all()

assert (
    citywide_monthly_df['Violent Incidents']
    <= citywide_monthly_df['Reported Incidents']
).all()

print(f"Total violent incidents: {total_violent_incidents:,}")

print(
    f"Percent violent: "
    f"{100 * total_violent_incidents / total_incidents:.2f}%"
)

print("Violent incident validation checks passed.")


# ============================================================
# PRINT AGGREGATION SUMMARY
# ============================================================

print("======================================")
print("MONTHLY AGGREGATION SUMMARY")
print("======================================")

print("First month:", agg_df['month_date'].min())
print("Last month:", agg_df['month_date'].max())

print(f"Total incidents: {total_incidents:,}")
print(f"Number of offense categories: {len(offense_categories)}")

print(f"Detailed monthly rows: {len(monthly_df):,}")
print(f"Community area monthly rows: {len(monthly_features_df):,}")
print(f"Citywide monthly rows: {len(citywide_monthly_df):,}")

print("Offense categories:")
print(offense_categories)

print("All aggregation checks passed.")