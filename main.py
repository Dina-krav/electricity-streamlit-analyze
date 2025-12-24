import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

from pathlib import Path
from csv_reader import read_electricity_csv_simple

st.set_page_config(
    page_title="Electricity Consumption Analyzer",
    layout="wide"
)

st.title("⚡Electricity Consumption Analyze")

uploaded = st.file_uploader("Upload CSV", type=["csv"])

if uploaded:
    df, client_name, meta = read_electricity_csv_simple(uploaded)
    st.write("Client:", client_name)
    st.caption(f"Hebrew export: {meta['hebrew_export']} | Table start row: {meta['table_start_row']}")

else:
    st.info("Please upload a CSV to start.")
    st.stop()

# ---- create datetime based on str (temporary, for aggregation only) ----
dt = pd.to_datetime(
    df["date"].astype(str) + " " + df["time"].astype(str),
    dayfirst=True,
    errors="coerce"
)

# ---- aggregate to hourly table ----
hourly = (
    df
    .assign(
        date = dt.dt.floor("D"),
        hour=dt.dt.hour      # hours ONLY (0–23)
    )
    .groupby(["date", "hour"], as_index=False)["kWh"]
    .sum()
)

#st.subheader("Hourly consumption")



# ---- add derived columns ----
hourly["dow"] = hourly["date"].dt.day_name()

hourly["season"] = hourly["date"].dt.month.map({
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Spring", 4: "Spring", 5: "Spring",
    6: "Summer", 7: "Summer", 8: "Summer",
    9: "Autumn", 10: "Autumn", 11: "Autumn"
})

hourly["time_of_day"] = hourly["hour"].map({
    0: "Night", 1: "Night", 2: "Night",
    3: "Morning", 4: "Morning", 5: "Morning",
    6: "Morning", 7: "Morning",
    8: "Afternoon", 9: "Afternoon",
    10: "Afternoon", 11: "Afternoon",
    12: "Afternoon",
    13: "Evening", 14: "Evening", 15: "Evening",
    16: "Evening", 17: "Evening", 18: "Evening",
    19: "Evening", 20: "Evening", 21: "Evening",
    22: "Night", 23: "Night"
})

# ---- format date to display nicely ----
display_hourly = hourly.copy()
display_hourly["date"] = display_hourly["date"].dt.strftime("%d/%m/%Y") # format date to display nicely
#st.dataframe(display_hourly.head(40))

# --- reorder columns for display ---
cols = [
    "date",
    "season",
    "dow",
    "time_of_day",
    "hour",
    "kWh"
]

display_hourly = display_hourly[cols]



#---- aggregate to daily table ----
daily = (
    df
    .assign(
         date=dt.dt.floor("D"), # dates ONLY (00:00:00)
        hour=dt.dt.hour      # hours ONLY (0–23)
    )
    .groupby("date", as_index=False)["kWh"]
    .sum()
)
# st.subheader("Daily consumption")
# st.dataframe(daily.head(40))    

# ===========================
tab_data, tab_graphs, tab_compare = st.tabs(["💾 data", "📊 Graphs", "📦 Package comparison"])
# Graphs tab (Season filter)
# =========================

with tab_data:
    st.dataframe(display_hourly.head(40))

with tab_graphs:
    st.header("📊 Consumption graphs")

    # describe data 
    kwh_series = display_hourly["kWh"]
    num_rows = len(kwh_series)
    avg_kwh = kwh_series.mean()
    min_kwh = kwh_series.min()
    max_kwh = kwh_series.max()

    st.subheader("Key consumption metrics")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Rows", f"{num_rows:,}")
    col2.metric("Avg kWh", f"{avg_kwh:.3f}")
    col3.metric("Min kWh", f"{min_kwh:.3f}")
    col4.metric("Max kWh", f"{max_kwh:.3f}")

    selected_season = st.selectbox(
        "Season s",
        ["All seasons", "Winter", "Spring", "Summer", "Autumn"],
        index=0
    )

    filtered = hourly.copy()
    if selected_season != "All seasons":
        filtered = filtered[filtered["season"] == selected_season]

    # ensure dow exists
    if "dow" not in filtered.columns:
        filtered["dow"] = filtered["date"].dt.day_name()

    # =========================
    # Row 1: Hourly avg
    # =========================
    with st.container(border=True):
        st.subheader("⏰ Hourly s (Avg kWh)")

        hourly_avg = (
            filtered.groupby("hour", as_index=False)["kWh"]
            .mean()
            .rename(columns={"kWh": "avg_kWh"})
            .sort_values("hour")
        )

        fig = px.line(
            hourly_avg, x="hour", y="avg_kWh", markers=True,
            labels={"hour": "Hour", "avg_kWh": "Avg kWh"}
        )
        fig.update_xaxes(
            range=[-0.5, 23.5],
            fixedrange=True,
            tickvals=list(range(24)),
            ticktext=[f"{h:02d}" for h in range(24)]
        )
        fig.update_yaxes(fixedrange=True)
        st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": False})

    # =========================
    # Row 2: Day of week avg
    # =========================
    with st.container(border=True):
        st.subheader("📅 Day of week s (Avg daily kWh)")

        daily = (
            filtered.groupby("date", as_index=False)["kWh"]
            .sum()
            .rename(columns={"kWh": "daily_kWh"})
        )
        daily["dow"] = daily["date"].dt.day_name()

        dow_avg = (
            daily.groupby("dow", as_index=False)["daily_kWh"]
            .mean()
            .rename(columns={"daily_kWh": "avg_daily_kWh"})
        )

        dow_order = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]
        dow_avg["dow"] = pd.Categorical(dow_avg["dow"], categories=dow_order, ordered=True)
        dow_avg = dow_avg.sort_values("dow")

        fig = px.bar(
                dow_avg,
                x="dow",
                y="avg_daily_kWh",
                labels={"dow": "Day of week", "avg_daily_kWh": "Avg daily kWh"}
            )

        
        fig.update_traces(
            marker_color=[
                "#d62728" if d in ["Friday", "Saturday"] else "#1f77b4"
                for d in dow_avg["dow"]
            ]
        )

        fig.update_layout(height=300)


        fig.update_xaxes(tickangle=0, fixedrange=True)
        fig.update_yaxes(fixedrange=True)
        st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": False})

    # =========================
    # Row 3: Season avg
    # =========================
    with st.container(border=True):
        st.subheader("🍂 Season s (Avg daily kWh)")

        daily = (
            filtered.groupby("date", as_index=False)["kWh"]
            .sum()
            .rename(columns={"kWh": "daily_kWh"})
        )

        season_map = {
            12:"Winter",1:"Winter",2:"Winter",
            3:"Spring",4:"Spring",5:"Spring",
            6:"Summer",7:"Summer",8:"Summer",
            9:"Autumn",10:"Autumn",11:"Autumn"
        }
        daily["season"] = daily["date"].dt.month.map(season_map)

        season_avg = (
            daily.groupby("season", as_index=False)["daily_kWh"]
            .mean()
            .rename(columns={"daily_kWh": "avg_daily_kWh"})
        )

        season_order = ["Winter","Spring","Summer","Autumn"]
        season_avg["season"] = pd.Categorical(season_avg["season"], categories=season_order, ordered=True)
        season_avg = season_avg.sort_values("season")

        fig = px.bar(
            season_avg, x="season", y="avg_daily_kWh",
            labels={"season": "Season", "avg_daily_kWh": "Avg daily kWh"}
        )

        season_colors = {
                "Winter": "#1f77b4",
                "Spring": "#2ca02c",
                "Summer": "#ff7f0e",
                "Autumn": "#8c564b"
            }

        fig.update_traces(
            marker_color=[season_colors[s] for s in season_avg["season"]]
        )

        fig.update_layout(height=300)

        fig.update_xaxes(tickangle=0, fixedrange=True)
        fig.update_yaxes(fixedrange=True)
        st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": False})

    # =========================
    # Row 4: Heatmap 
    # =========================
    with st.container(border=True):
        st.subheader("🔥 Week × Hour heatmap (Avg kWh)")

        hod = (
            filtered.groupby(["dow", "hour"], as_index=False)["kWh"]
            .mean()
            .rename(columns={"kWh": "avg_kWh"})
        )

        dow_order = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
        hod["dow"] = pd.Categorical(hod["dow"], categories=dow_order, ordered=True)
        hod = hod.sort_values(["dow", "hour"])

        pivot = hod.pivot(index="dow", columns="hour", values="avg_kWh")
        pivot = pivot.reindex(columns=list(range(24)))
        pivot = pivot.apply(pd.to_numeric, errors="coerce")

        if pivot.empty or pivot.isna().all().all():
            st.warning("No data available for this selection.")
        else:
            baseline = float(pivot.stack().mean())

            fig = go.Figure(
                data=go.Heatmap(
                    z=pivot.values,
                    x=pivot.columns.tolist(),
                    y=pivot.index.astype(str).tolist(),
                    colorscale="Reds",
                    zmid=baseline
                )
            )

            fig.update_layout(height=650)
            fig.update_xaxes(
                range=[-0.5, 23.5],
                fixedrange=True,
                tickvals=list(range(24)),
                ticktext=[f"{h:02d}" for h in range(24)]
            )
            fig.update_yaxes(fixedrange=True)
            st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": False})


# =========================
# Package Comparison 
# ============================================================

with tab_compare:

    st.header("📦 Package comparison")

    # -------------------------
    # Pricing assumptions
    # -------------------------
    TARIF = 54.25   # agorot per kWh
    VAT = 0.18
    gross = (TARIF * (1 + VAT)) / 100.0  # NIS per kWh

    st.caption(
        f"Calculation based on tarif {TARIF} agorot per kWh + {int(VAT*100)}% VAT"
    )

    # -------------------------
    # Prepare base table
    # -------------------------
    h = hourly.copy()
    h["year"] = h["date"].dt.year
    h["month"] = h["date"].dt.month

    # Sunday=0 ... Saturday=6
    h["weekday"] = (h["date"].dt.weekday + 1) % 7
    is_weekday = h["weekday"].between(0, 4)   # Sun–Thu
    night = (h["hour"].between(0, 7)) | (h["hour"] == 23)

    base_cost = h["kWh"] * gross

    # -------------------------
    # Package costs
    # -------------------------
    h["100%_payment"] = base_cost
    h["6%_PowerPartner"] = base_cost * 0.94
    h["6.5%_SUPERPOWER"] = base_cost * 0.935
    h["7%_Amisragaz"] = base_cost * 0.93
    h["10%_HOT_e_triple"] = base_cost * 0.90

    h["15%_Daytime"] = np.where(
        (h["hour"].between(7, 17)) & is_weekday,
        base_cost * 0.85,
        base_cost
    )

    h["20%_Night"] = np.where(
        night,
        base_cost * 0.80,
        base_cost
    )

    package_cols = [
        "100%_payment",
        "6%_PowerPartner",
        "6.5%_SUPERPOWER",
        "7%_Amisragaz",
        "10%_HOT_e_triple",
        "15%_Daytime",
        "20%_Night",
    ]

    # -------------------------
    # Monthly & yearly tables
    # -------------------------
    monthly = (
        h.groupby(["year", "month"], as_index=False)[package_cols]
         .sum()
         .sort_values(["year", "month"])
    )

    st.subheader("📋 Monthly costs — all packages")
    st.dataframe(monthly, use_container_width=True)

    yearly = (
        monthly.groupby("year", as_index=False)[package_cols]
               .sum()
               .sort_values("year")
    )

    st.subheader("📋 Yearly costs — all packages")
    st.dataframe(yearly, use_container_width=True)

    # -------------------------
    # Top 3 packages
    # -------------------------
    years = sorted(monthly["year"].unique())
    selected_year = st.selectbox("Select year", years, index=len(years) - 1)

    y = monthly[monthly["year"] == selected_year]

    avg_year = y[package_cols].mean()
    baseline_100 = float(avg_year["100%_payment"])

    top3 = (
        avg_year.sort_values()
        .head(3)
        .rename("avg_cost")
        .reset_index()
        .rename(columns={"index": "Package"})
    )

    top3["saving_monthly_vs_100"] = baseline_100 - top3["avg_cost"]

    top3["label"] = (
        "₪" + top3["avg_cost"].round(0).astype(int).astype(str)
        + "\n↓ ₪" + top3["saving_monthly_vs_100"].round(0).astype(int).astype(str)
    )

    st.subheader(f"🏆 Top 3 packages — average monthly cost ({selected_year})")
    st.caption(
        "Values are **average per month** in the selected year. "
        "Savings are compared to the **100% (no-discount)** package."
    )

    st.dataframe(
        top3[["Package", "avg_cost", "saving_monthly_vs_100"]],
        use_container_width=True
    )

    fig = px.bar(
        top3,
        x="Package",
        y="avg_cost",
        title="Top 3 packages — average monthly cost",
    )

    fig.update_yaxes(range=[0, 1000], title="Average monthly cost (NIS)")
    fig.update_traces(
        text=top3["label"],
        textposition="outside",
        textfont_size=13,
        marker_color="#1f77b4",
    )

    fig.update_xaxes(tickangle=-25, fixedrange=True)
    fig.update_layout(height=450)

    st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": False})
