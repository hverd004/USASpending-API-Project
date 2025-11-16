import json

import streamlit as st
import pydeck as pdk
import pandas as pd
import requests


# --- Base URLs ---
BASE_URL = "https://api.usaspending.gov/api/v2"
GRAB_ALL_AGENCIES_URL = f"{BASE_URL}/references/toptier_agencies/"
BUDGETARY_RESOURCES_URL = f"{BASE_URL}/agency/{{code}}/budgetary_resources/"
SPENDING_EXPLORER_URL = f"{BASE_URL}/spending/"
AGENCY_INFO_URL = f"{BASE_URL}/agency/"

STATE_COORDS = pd.DataFrame([
    ["AL", 32.377716, -86.300568],
    ["AK", 58.301598, -134.420212],
    ["AZ", 33.448376, -112.074036],
    ["AR", 34.746483, -92.289597],
    ["CA", 38.576668, -121.493629],
    ["CO", 39.739227, -104.984856],
    ["CT", 41.764046, -72.682198],
    ["DE", 39.157307, -75.519722],
    ["FL", 30.438118, -84.281296],
    ["GA", 33.749027, -84.388229],
    ["HI", 21.307442, -157.857376],
    ["ID", 43.617775, -116.199722],
    ["IL", 39.798363, -89.654961],
    ["IN", 39.768623, -86.162643],
    ["IA", 41.591087, -93.603729],
    ["KS", 39.048191, -95.677956],
    ["KY", 38.186722, -84.875374],
    ["LA", 30.457069, -91.187393],
    ["ME", 44.307167, -69.781693],
    ["MD", 38.978764, -76.490936],
    ["MA", 42.358162, -71.063698],
    ["MI", 42.733635, -84.555328],
    ["MN", 44.955097, -93.102211],
    ["MS", 32.303848, -90.182106],
    ["MO", 38.579201, -92.172935],
    ["MT", 46.585709, -112.018417],
    ["NE", 40.808075, -96.699654],
    ["NV", 39.163914, -119.766121],
    ["NH", 43.206898, -71.537994],
    ["NJ", 40.220596, -74.759712],
    ["NM", 35.68224, -105.939728],
    ["NY", 42.652843, -73.757874],
    ["NC", 35.78043, -78.639099],
    ["ND", 46.82085, -100.783318],
    ["OH", 39.961346, -82.999069],
    ["OK", 35.492207, -97.503342],
    ["OR", 44.938461, -123.030403],
    ["PA", 40.264378, -76.883598],
    ["RI", 41.830914, -71.414963],
    ["SC", 34.000343, -81.033211],
    ["SD", 44.367031, -100.346405],
    ["TN", 36.16581, -86.784241],
    ["TX", 30.27467, -97.740349],
    ["UT", 40.777477, -111.888237],
    ["VT", 44.262436, -72.580536],
    ["VA", 37.538857, -77.43364],
    ["WA", 47.035805, -122.905014],
    ["WV", 38.336246, -81.612328],
    ["WI", 43.074684, -89.384445],
    ["WY", 41.140259, -104.820236],
], columns=["State", "lat", "lon"])

# --- Ensure saved agencies storage exists ---
if "saved_agencies" not in st.session_state:
    st.session_state.saved_agencies = {}  # {name: code}


# -------------------------------API CALLING FUNCTIONS/DATA FUNCTIONS---------------------------------------------------------------
def get_top_spending_agencies(year=2024, quarter="4"):
    payload = {
        "type": "agency",
        "filters": {"fy": str(year), "quarter": str(quarter)}
    }
    response = requests.post(SPENDING_EXPLORER_URL, json=payload)
    response.raise_for_status()
    data = response.json()
    df = pd.DataFrame(data.get("results", []))
    if df.empty:
        return df
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0)
    df = df[~df["name"].str.contains("unreported", case=False, na=False)]
    df = df.sort_values("amount", ascending=False).head(15)
    df.reset_index(drop=True, inplace=True)
    df = df.rename(columns={"name": "Agency", "amount": "Amount ($)"})
    if "link" in df.columns:
        df = df.drop(columns=["link"])
    if "id" in df.columns:
        df = df.drop(columns=["id"])
    if "type" in df.columns:
        df = df.drop(columns=["type"])
    return df


def get_agency_mission(agency_code):
    url = f"{AGENCY_INFO_URL}{agency_code}/"
    response = requests.get(url)
    response.raise_for_status()
    data = response.json()
    return data.get("mission", "No mission available.")


def get_agency_spending_trend(toptier_code, start_year=2017, end_year=2024, progress_callback=None):
    records = []
    total_years = end_year - start_year + 1
    for idx, year in enumerate(range(start_year, end_year + 1), start=1):
        url = BUDGETARY_RESOURCES_URL.format(code=toptier_code)
        response = requests.get(url, params={"fiscal_year": year})
        if response.status_code == 200:
            data = response.json()
            years_data = data.get("agency_data_by_year", [])
            for r in years_data:
                if r.get("fiscal_year") == year:
                    records.append({
                        "Fiscal Year": year,
                        "Amount ($)": r.get("agency_total_obligated", 0)
                    })
                    break
        if progress_callback:
            progress_callback(idx)
    return pd.DataFrame(records).sort_values("Fiscal Year", ascending=False)



def get_state_spending_by_state(year=2024):
    """
    Returns total federal spending by state for a given fiscal year.
    """
    url = f"{BASE_URL}/search/spending_by_geography/"

    # Fiscal year boundaries (FY2024 → Oct 1, 2023 – Sep 30, 2024)
    start_date = f"{year-1}-10-01"
    end_date = f"{year}-09-30"

    payload = {
        "scope": "recipient_location",
        "geo_layer": "state",
        "filters": {
            "time_period": [
                {
                    "start_date": start_date,
                    "end_date": end_date
                }
            ]
        }
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    response = requests.post(url, data=json.dumps(payload), headers=headers)
    if not response.ok:
        st.error(f"API Error {response.status_code}: {response.text}")
        response.raise_for_status()

    data = response.json()
    results = data.get("results", [])

    if not results:
        return pd.DataFrame(columns=["State", "Amount ($)"])

    df = pd.DataFrame(results)[["shape_code", "aggregated_amount"]]
    df = df.rename(columns={
        "shape_code": "State",
        "aggregated_amount": "Amount ($)"
    })

    # Add coordinates for plotting
    df = df.merge(STATE_COORDS, on="State", how="left")
    df["Amount ($)"] = pd.to_numeric(df["Amount ($)"], errors="coerce").fillna(0)
    df = df.dropna(subset=["lat", "lon"])

    return df

# -------------------------------------------------USER VISUALS/INTERACTIONS -----------------------------------------------
def submit_consent():
    if st.session_state.consent_checkbox:
        st.session_state.consent_given = True
    else:
        st.warning("You must read the Acknowledgements before proceeding.")


def ack_page():
    st.write("""
        Before we begin, please take a moment to read the following acknowledgements:

        **acknowledgements:**
        - This website is designed to provide the average person a quick, easy to understand view of federal budgeting in the USA.
        - The data presented on this website is retrieved directly from the USA government.
        - The data has been simplified for easier understanding of general spending habits and budgeted amounts.
        - The data presented begun collection in 2017, thus financial data for 2016 and prior is not available for view on this website.
        - For greater detailed views of US spending habits please go to https://www.usaspending.gov/
        """)

    # Use a checkbox with a key to track state in session_state
    st.checkbox("I have read the acknowledgements and understand what to expect when using this website",
                key="consent_checkbox")

    # Button triggers submit_consent callback that updates consent_given
    st.button("Submit Consent", on_click=submit_consent)

    # Show success only if consent was given
    if st.session_state.get("consent_given", False):
        st.success("Acknowledgement submitted successfully. You can now use the app.")

def page_home():
    st.header("🏁 Start Here")

    st.write("Add agencies once, then select them from dropdowns across the app.")

    name_input = st.text_input("Enter agency name or abbreviation:", placeholder="ex. Department of Defense, NASA, usda")
    code_input = st.text_input("or enter Agency Code:", placeholder="ex. 097, 020")

    if st.button("➕ Add"):
        if name_input and code_input:
            st.error("Please only input to 1 field at a time.")
        else:
            if not code_input:
                found = False
                response = requests.get(GRAB_ALL_AGENCIES_URL)
                response.raise_for_status()
                data = response.json()
                agencies = data.get("results", [])
                input_name_lower = name_input.lower()
                for agency in agencies:
                    agency_name = agency.get("agency_name", "")
                    agency_name_lower = agency.get("agency_name", "").lower()
                    agency_abbr = agency.get("abbreviation", "").lower()
                    if input_name_lower == agency_name_lower or input_name_lower == agency_abbr:
                        code_input = agency["toptier_code"]
                        st.session_state.saved_agencies[agency_name] = code_input
                        st.success(f"Added: {code_input} — {agency_name}")
                        found = True
                        break
                if(not found):
                    st.error(f"Agency not found. Please check agency name.")
            else:
                try:
                    r = requests.get(f"{AGENCY_INFO_URL}{code_input}/")
                    r.raise_for_status()
                    name_input = r.json()["name"]
                except:
                    name_input = "Unknown Agency"

                st.session_state.saved_agencies[name_input] = code_input
                st.success(f"Added: {code_input} — {name_input}")

    st.subheader("📌 Saved Agencies")
    if st.session_state.saved_agencies:
        st.dataframe(pd.DataFrame(
            [{"Code": c, "Name": n} for c, n in st.session_state.saved_agencies.items()]
        ))
    else:
        st.info("No agencies saved yet.")

def page_mission_lookup():
    st.header("🏛 Agency Mission Lookup")

    if not st.session_state.saved_agencies:
        st.warning("No saved agencies yet. Go to 'Add Agencies'.")
        return

    agency_name = st.selectbox("Select Agency:", list(st.session_state.saved_agencies.keys()))
    if st.button("Show Mission"):
        agency_code = st.session_state.saved_agencies[agency_name]  # <-- get value
        mission = get_agency_mission(agency_code)
        st.info(mission)


def page_top_spending():
    st.header("💵 Top Funded Agencies by Year")
    year = st.number_input("Fiscal Year", min_value=2017, max_value=2024, value=2024)
    #quarter = st.number_input("Quarter", min_value=1, max_value=4, value=4)
    if st.button("Show Funding"):
        df = get_top_spending_agencies(year)
        if not df.empty:
            df_display = df.copy()
            df_display["Amount ($)"] = df_display["Amount ($)"].map("${:,.0f}".format)
            st.dataframe(df_display, width="stretch")
            #fix bar chart
            df_sorted = df.sort_values(by="Amount ($)", ascending=False)
            df_sorted['Agency'] = pd.Categorical(df_sorted['Agency'], categories=df_sorted['Agency'], ordered=True)

            st.bar_chart(df_sorted.set_index("Agency")["Amount ($)"])
        else:
            st.warning("No data found.")


def page_spending_trend():
    st.header("📈 Funding Trend Since 2017")

    if not st.session_state.saved_agencies:
        st.warning("No saved agencies yet. Go to 'Add Agencies'.")
        return

    agency_name = st.selectbox("Select Agency:", list(st.session_state.saved_agencies.keys()))
    agency_code = st.session_state.saved_agencies[agency_name]  # <-- get value

    if st.button("Show Trend"):
        progress_bar = st.progress(0)
        progress_text = st.empty()  # Placeholder for progress text

        total_years = 2024 - 2017 + 1  # or parametrize

        def update_progress(i):
            progress_bar.progress(i / total_years)
            progress_text.text(f"Loading year {i} of {total_years}")

        # Modified get_agency_spending_trend to call update_progress with current year index
        trend_df = get_agency_spending_trend(agency_code, progress_callback=update_progress)

        progress_bar.empty()
        progress_text.empty()

        if not trend_df.empty:
            trend_df_plot = trend_df.copy()
            trend_df_plot["Fiscal Year"] = trend_df_plot["Fiscal Year"].astype(str)

            st.line_chart(trend_df_plot.set_index("Fiscal Year")["Amount ($)"], width="stretch")

            display_df = trend_df.copy()
            display_df["Amount ($)"] = display_df["Amount ($)"].map("${:,.0f}".format)
            st.dataframe(display_df)
        else:
            st.warning("No data found.")


def page_state_map():
    st.header("🗺 Total Federal Funding by State")

    year = st.number_input("Fiscal Year", min_value=2017, max_value=2024, value=2024)

    if st.button("Show State Funding Map"):
        df = get_state_spending_by_state(year)
        if df.empty:
            st.warning("No geographic spending data found.")
            return
        max_amount = df["Amount ($)"].max()
        # Scale height (adjust multiplier to get reasonable bar heights)
        df["elevation"] = df["Amount ($)"] / max_amount * 500000  # meters
        df["tooltip_text"] = df.apply(
            lambda row: f"{row['State']}\n${row['Amount ($)']:,}", axis=1
        )

        def get_color(amount):
            # Normalize to 0–1
            ratio = amount / max_amount
            # Interpolate between yellow → orange → gold
            r = 255
            g = int(255 - 115 * ratio)  # 255→140
            b = int(100 - 100 * ratio)  # 100→0
            return [r, g, b, 200]

        # Add a color column
        df["color"] = df["Amount ($)"].apply(get_color)

        layer = pdk.Layer(
            "ColumnLayer",
            data=df,
            get_position='[lon, lat]',
            get_elevation="elevation",
            elevation_scale=1,
            radius=50000,  # radius of the column base
            get_fill_color="color",
            pickable=True,
            auto_highlight=True
        )

        view_state = pdk.ViewState(
            latitude=39.8283,  # center of the US
            longitude=-98.5795,
            zoom=3,
            pitch=45,  # tilt for 3D effect
        )
        tooltip = {"text": "{tooltip_text}"}
        st.pydeck_chart(pdk.Deck(
            layers=[layer],
            initial_view_state=view_state,
            tooltip=tooltip
        ))

        # Table for reference
        #display_df = df.copy()
        #display_df["Amount ($)"] = display_df["Amount ($)"].map("${:,.0f}".format)
        #st.dataframe(display_df)


# ------------------------------------------------PAGES----------------------------------------------------
st.title("💸 U.S. Federal Agency Explorer")
if "consent_given" not in st.session_state:
    st.session_state.consent_given = False

if not st.session_state.consent_given:
    pages = {
    "Acknowledgements": ack_page
    }
else:
    # Consent given: show full app navigation and pages
    pages = {
        "➕ Add Agencies": page_home,
        "🏛 Agency Mission": page_mission_lookup,
        "📊 Funding Trends of Agency": page_spending_trend,
        "💵 Top Funded Agencies": page_top_spending,
        "🗺 Funding by State Map": page_state_map,
    }

st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to:", list(pages.keys()))
pages[page]()
