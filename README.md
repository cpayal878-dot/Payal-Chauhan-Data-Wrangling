Payal Chauhan — Data Wrangling & Visualization

Turning Data into Insights

Team Members: Pragati Chauhan • Divya Yadav • Riya Sharma • Ananya Gupta

Technologies: Python, Pandas, Matplotlib, Seaborn, Flask, Chart.js, SQLite

---

Project Highlights

1. Real-World Dataset

- Source: "data/superstore_raw.csv"
- 10,800 raw rows.
- Three merged datasets: Orders, Regional Managers/People, and Returns.

2. Automated 8-Step Pandas ETL Pipeline

- Encoding recovery (latin1).
- Sheet extraction.
- Whitespace normalization.
- Burlington, VT postal code imputation (05401).
- Duplicate removal.
- Relational joins.
- 13 engineered features.
- IQR-based outlier flagging.

Final Output: 9,993 clean rows × 34 columns, saved to SQLite and CSV.

3. Interactive Atmospheric Experience

- Day/Night mode with animated visual effects.
- Animated Sun, drifting clouds, Crescent Moon and twinkling stars.
- Live snowfall using HTML5 Canvas.
- Gentle, Heavy and Off snowfall modes.

Application Modules

Route| Description
"/"| Home Page
"/overview"| Project Overview & Architecture
"/wrangling"| Data Wrangling Pipeline
"/visualizations"| Interactive BI Dashboard
"/matplotlib-lab"| Matplotlib & Seaborn Studio
"/dataset"| Dataset Explorer
"/analysis"| Executive Analysis
"/team"| Team Profiles
"/documentation"| Documentation & Deployment Roadmap
"/login"| Admin Sign In
"/admin"| Admin Console
"/admin/upload"| Data Upload
"/admin/records"| Records Management
"/admin/settings"| Admin Settings
"/admin/logs"| Activity Logs

Visualization Features

- Interactive Chart.js dashboards.
- Cross-filtered visualizations.
- Six high-resolution Matplotlib and Seaborn figures.
- CSV downloads and dataset exploration.
- Before-and-after data comparison.

Technologies Used

- Python
- Pandas
- Matplotlib
- Seaborn
- Flask
- Chart.js
- SQLite
- HTML5 Canvas

Quick Start

1. Install dependencies

pip install -r requirements.txt

2. Run the application

python app.py

3. Open in your browser

http://127.0.0.1:5000

Admin Security

Admin access is protected. Configure demo credentials locally and never publish passwords or secret keys in a public repository.

---

Project by Payal Chauhan & Team

Turning Data into Insights.
