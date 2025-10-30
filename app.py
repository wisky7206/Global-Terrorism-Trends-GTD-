import os
import pandas as pd
import numpy as np
from typing import List, Optional

import plotly.express as px
import plotly.graph_objects as go

from dash import Dash, dcc, html, Input, Output, State, ctx
import dash_bootstrap_components as dbc

DATA_PATH = r"C:\Users\harkp\Desktop\bidata\dataset.csv"

# Global Plotly styling (dark)
px.defaults.template = "plotly_dark"
px.defaults.color_continuous_scale = "Inferno"


def load_data(csv_path: str) -> pd.DataFrame:
	if not os.path.exists(csv_path):
		raise FileNotFoundError(f"Dataset not found at {csv_path}")
	# Low-memory off to avoid dtype guessing across chunks; latin-1 tolerates non-UTF8 bytes
	df = pd.read_csv(csv_path, low_memory=False, encoding="latin1")
	# Ensure essential columns exist
	required_cols = [
		"eventid", "iyear", "imonth", "iday",
		"country_txt", "region_txt", "provstate", "city",
		"latitude", "longitude",
		"attacktype1_txt", "targtype1_txt", "weaptype1_txt",
		"success", "gname", "nkill", "nwound",
	]
	missing = [c for c in required_cols if c not in df.columns]
	if missing:
		raise ValueError(f"Missing required columns: {missing}")

	# Coerce numeric
	for col in ["iyear", "imonth", "iday", "success"]:
		df[col] = pd.to_numeric(df[col], errors="coerce")
	for col in ["nkill", "nwound", "latitude", "longitude"]:
		df[col] = pd.to_numeric(df[col], errors="coerce")

	# Normalize strings
	for col in [
		"country_txt", "region_txt", "provstate", "city",
		"attacktype1_txt", "targtype1_txt", "weaptype1_txt", "gname",
	]:
		df[col] = df[col].astype(str).str.strip()

	# Casualties
	df["nkill"] = df["nkill"].fillna(0)
	df["nwound"] = df["nwound"].fillna(0)
	df["casualties"] = df["nkill"] + df["nwound"]

	# Useful flags
	df["gname_clean"] = df["gname"].replace({"Unknown": np.nan})

	# Drop rows without year or country
	df = df.dropna(subset=["iyear", "country_txt"]).copy()
	df["iyear"] = df["iyear"].astype(int)

	return df


def build_choropleth(df: pd.DataFrame) -> go.Figure:
	country_counts = (
		df.groupby("country_txt", as_index=False)["eventid"].count().rename(columns={"eventid": "incidents"})
	)
	fig = px.choropleth(
		country_counts,
		locations="country_txt",
		locationmode="country names",
		color="incidents",
		hover_name="country_txt",
		hover_data={"incidents": True},
		labels={"incidents": "Incidents"},
		title="Global Terrorism Incidents by Country",
	)
	fig.update_layout(margin=dict(l=0, r=0, t=48, b=0))
	return fig


def build_stacked_bar(df: pd.DataFrame, years: List[int]) -> go.Figure:
	# Ensure all years present in x-axis for continuity
	year_min, year_max = min(years), max(years)
	all_years = pd.Index(range(year_min, year_max + 1), name="iyear")
	grouped = (
		df.groupby(["iyear", "attacktype1_txt"], as_index=False)["eventid"].count()
		.rename(columns={"eventid": "incidents"})
	)
	# Pivot to ensure missing years show as 0
	pivot = grouped.pivot_table(index="iyear", columns="attacktype1_txt", values="incidents", fill_value=0)
	pivot = pivot.reindex(all_years, fill_value=0)
	pivot = pivot.reset_index()
	fig = px.bar(
		pivot,
		x="iyear",
		y=pivot.columns.drop("iyear"),
		title="Attack Trends Over Time (Stacked by Attack Type)",
		labels={"iyear": "Year", "value": "Incidents", "variable": "Attack Type"},
	)
	fig.update_layout(barmode="stack", xaxis=dict(dtick=5), margin=dict(l=0, r=0, t=48, b=0))
	return fig


def build_treemap(df: pd.DataFrame) -> go.Figure:
	# Exclude Unknown and take top 50
	mask = df["gname_clean"].notna()
	top = (
		df.loc[mask].groupby("gname_clean", as_index=False)["eventid"].count()
		.rename(columns={"eventid": "incidents"})
		.sort_values("incidents", ascending=False)
		.head(50)
	)
	fig = px.treemap(
		top,
		path=["gname_clean"],
		values="incidents",
		title="Top Perpetrator Groups (by Incident Count)",
	)
	fig.update_layout(margin=dict(l=0, r=0, t=48, b=0))
	return fig


def build_bubble_plot(df: pd.DataFrame) -> go.Figure:
	agg = (
		df.groupby(["region_txt", "attacktype1_txt"], as_index=False)["nkill"].sum().rename(columns={"nkill": "fatalities"})
	)
	if (agg["fatalities"] <= 0).all():
		agg["fatalities"] = 1
	fig = px.scatter(
		agg,
		x="region_txt",
		y="attacktype1_txt",
		size="fatalities",
		color="region_txt",
		labels={"region_txt": "Region", "attacktype1_txt": "Attack Type", "fatalities": "Fatalities"},
		title="Casualties by Region and Attack Type (Bubble Size = Fatalities)",
		size_max=42,
	)
	fig.update_layout(legend_title_text="Region", margin=dict(l=0, r=0, t=48, b=0))
	return fig


# App init with Bootstrap dark theme
external_stylesheets = [dbc.themes.DARKLY]
app = Dash(__name__, external_stylesheets=external_stylesheets)
app.title = "Global Terrorism Dashboard"

# Data
DF = load_data(DATA_PATH)

# Global filter ranges
YEAR_MIN = int(DF["iyear"].min())
YEAR_MAX = int(DF["iyear"].max())
REGIONS = sorted(DF["region_txt"].dropna().unique().tolist())


def card(title: str, body_component):
	return dbc.Card([
		dbc.CardHeader(title, className="fw-semibold"),
		dbc.CardBody(body_component)
	], className="shadow-sm", color="dark", inverse=True)


app.layout = dbc.Container([
	dbc.Navbar(
		dbc.Container([
			dbc.NavbarBrand("Global Terrorism Trends (GTD)", className="ms-2 fw-bold")
		]),
		color="dark",
		dark=True,
		sticky="top",
		className="mb-3 border-bottom"
	),

	# Filters row
	dbc.Row([
		dbc.Col([
			dbc.Label("Region (global filter)"),
			dcc.Dropdown(
				options=[{"label": r, "value": r} for r in REGIONS],
				value=[],
				id="region-filter",
				multi=True,
				placeholder="All regions",
			)
		], md=4, xs=12, className="mb-3"),
		dbc.Col([
			dbc.Label("Year Range (global filter)"),
			dcc.RangeSlider(
				min=YEAR_MIN,
				max=YEAR_MAX,
				value=[YEAR_MIN, YEAR_MAX],
				step=1,
				allowCross=False,
				marks={y: str(y) for y in range(YEAR_MIN, YEAR_MAX + 1, max(1, (YEAR_MAX - YEAR_MIN) // 10))},
				id="year-range",
			)
		], md=6, xs=12, className="mb-3"),
		dbc.Col([
			dbc.Label("\u00A0"),
			dbc.Button("Clear Selections", id="clear-selections", color="secondary", outline=True, className="w-100")
		], md=2, xs=12, className="mb-3"),
	]),

	# First row: Choropleth and Stacked Bar
	dbc.Row([
		dbc.Col(card("Global Incident Heatmap (Choropleth)", dcc.Graph(id="choropleth", config={"displayModeBar": False}, style={"height": "480px"})), md=6, xs=12, className="mb-3"),
		dbc.Col(card("Attack Trends Over Time (Stacked)", dcc.Graph(id="stacked-bar", config={"displayModeBar": False}, style={"height": "480px"})), md=6, xs=12, className="mb-3"),
	]),

	# Second row: Treemap and Bubble Plot
	dbc.Row([
		dbc.Col(card("Top Perpetrator Groups (Treemap)", dcc.Graph(id="treemap", config={"displayModeBar": False}, style={"height": "480px"})), md=6, xs=12, className="mb-3"),
		dbc.Col(card("Casualties by Region & Attack Type (Bubble Plot)", dcc.Graph(id="bubble-plot", config={"displayModeBar": False}, style={"height": "480px"})), md=6, xs=12, className="mb-3"),
	]),

	dbc.Row([
		dbc.Col(html.Footer("Data: Global Terrorism Database (GTD)", className="text-muted small py-3"))
	])
], fluid=True, className="px-3")


def apply_filters(
	df: pd.DataFrame,
	regions: Optional[List[str]],
	year_range: Optional[List[int]],
	country: Optional[str],
	clicked_year: Optional[int],
	group: Optional[str],
) -> pd.DataFrame:
	filtered = df
	if regions:
		filtered = filtered[filtered["region_txt"].isin(regions)]
	if year_range and len(year_range) == 2:
		filtered = filtered[(filtered["iyear"] >= year_range[0]) & (filtered["iyear"] <= year_range[1])]
	if clicked_year is not None:
		filtered = filtered[filtered["iyear"] == int(clicked_year)]
	if country:
		filtered = filtered[filtered["country_txt"] == country]
	if group:
		filtered = filtered[filtered["gname"] == group]
	return filtered


# Consolidated selection store handler to avoid duplicate outputs
@app.callback(
	Output("store-country", "data"),
	Output("store-year-click", "data"),
	Output("store-group", "data"),
	Input("clear-selections", "n_clicks"),
	Input("choropleth", "clickData"),
	Input("stacked-bar", "clickData"),
	Input("treemap", "clickData"),
	State("store-country", "data"),
	State("store-year-click", "data"),
	State("store-group", "data"),
	prevent_initial_call=True,
)

def update_selection_stores(n_clicks, choropleth_click, bar_click, treemap_click, current_country, current_year, current_group):
	trigger = ctx.triggered_id
	if trigger == "clear-selections":
		return None, None, None
	if trigger == "choropleth":
		country = None
		if choropleth_click:
			country = choropleth_click.get("points", [{}])[0].get("location")
		if current_country and country == current_country:
			return None, current_year, current_group
		return country, current_year, current_group
	if trigger == "stacked-bar":
		year_val = current_year
		if bar_click:
			pt = bar_click.get("points", [{}])[0]
			y = pt.get("x")
			if y is not None:
				year_val = int(y)
		if current_year is not None and year_val == current_year:
			return current_country, None, current_group
		return current_country, year_val, current_group
	if trigger == "treemap":
		grp = current_group
		if treemap_click:
			pt = treemap_click.get("points", [{}])[0]
			label = pt.get("label")
			if label:
				grp = label
		if current_group and grp == current_group:
			return current_country, current_year, None
		return current_country, current_year, grp
	return current_country, current_year, current_group


# Update all figures
@app.callback(
	Output("choropleth", "figure"),
	Output("stacked-bar", "figure"),
	Output("treemap", "figure"),
	Output("bubble-plot", "figure"),
	Input("region-filter", "value"),
	Input("year-range", "value"),
	Input("store-country", "data"),
	Input("store-year-click", "data"),
	Input("store-group", "data"),
)

def update_figures(regions, year_range, sel_country, sel_year, sel_group):
	regions = regions or []
	filtered = apply_filters(DF, regions, year_range, sel_country, sel_year, sel_group)

	choropleth_fig = build_choropleth(filtered)
	years_for_bar = [
		int(year_range[0]) if year_range else YEAR_MIN,
		int(year_range[1]) if year_range else YEAR_MAX,
	]
	stacked_bar_fig = build_stacked_bar(DF[(DF["region_txt"].isin(regions))] if regions else DF, years_for_bar)
	if sel_year is not None:
		stacked_bar_fig.add_vline(x=sel_year, line_width=2, line_dash="dash", line_color="#eee")

	treemap_fig = build_treemap(filtered)
	bubble_fig = build_bubble_plot(filtered)

	return choropleth_fig, stacked_bar_fig, treemap_fig, bubble_fig


# Hidden stores live outside layout cards
app.layout.children.insert(3, dcc.Store(id="store-country"))
app.layout.children.insert(4, dcc.Store(id="store-year-click"))
app.layout.children.insert(5, dcc.Store(id="store-group"))


if __name__ == "__main__":
	app.run_server(host="127.0.0.1", port=8050, debug=True)
