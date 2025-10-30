# Global Terrorism Dashboard (GTD)

Interactive Dash app to visualize global terrorism trends (1970–present) using the Global Terrorism Database.

## Dataset
- Download the dataset from Kaggle: [Kaggle Dataset: Global Terrorism Database (GTD)](https://www.kaggle.com/datasets/START-UMD/gtd)
- Save the CSV as `dataset.csv` in the project root (same folder as `app.py`). The file is git-ignored by default.

## Prerequisites
- Python 3.10+

## Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

## Run
```powershell
python app.py
```
Then open `http://localhost:8050` in your browser.

## Features
- Global choropleth of incidents by country
- Stacked bar of incidents by year segmented by attack type
- Treemap of top perpetrator groups (excludes "Unknown")
- Bubble plot of fatalities by region and attack type
- Global filters: Region multi-select, Year range slider
- Cross-filtering: clicking country, year (bar), or group (treemap) filters all charts; Clear Selections resets
- Dark theme UI (Bootstrap Darkly + Plotly Dark)

## Required Columns
`eventid, iyear, imonth, iday, country_txt, region_txt, provstate, city, latitude, longitude, attacktype1_txt, targtype1_txt, weaptype1_txt, success, gname, nkill, nwound`

If columns are missing, the app will raise a clear error on startup.
