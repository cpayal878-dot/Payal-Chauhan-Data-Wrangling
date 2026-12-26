"""
Payal Chauhan - Matplotlib & Seaborn Publication Chart Generator
Generates 6 high-DPI analytical figures from the real cleaned Superstore dataset.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns

BASE_DIR = Path(__file__).resolve().parent.parent
CLEANED_CSV_PATH = BASE_DIR / "data" / "superstore_cleaned.csv"
CHARTS_DIR = BASE_DIR / "static" / "charts"

# Payal Chauhan Royal Purple & Champagne Gold Palette
PURPLE_DARK = "#2E1065"
PURPLE = "#5B21B6"
VIOLET = "#7C3AED"
LAVENDER = "#A78BFA"
LILAC = "#DDD6FE"
GOLD = "#D97706"
GOLD_LIGHT = "#F59E0B"
EMERALD = "#10B981"
ROSE = "#E11D48"
SLATE = "#334155"
BG_SOFT = "#FAF8FF"

PALETTE_CAT = [PURPLE, GOLD_LIGHT, "#0EA5E9", EMERALD]


def _style_setup() -> None:
    sns.set_theme(style="whitegrid", font_scale=1.0)
    plt.rcParams.update(
        {
            "figure.facecolor": BG_SOFT,
            "axes.facecolor": "#FFFFFF",
            "axes.edgecolor": "#E2D9F3",
            "axes.labelcolor": PURPLE_DARK,
            "axes.titlecolor": PURPLE_DARK,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "xtick.color": SLATE,
            "ytick.color": SLATE,
            "grid.color": "#EFEAF9",
            "grid.linewidth": 0.9,
            "font.family": "DejaVu Sans",
            "savefig.facecolor": BG_SOFT,
            "savefig.dpi": 160,
        }
    )


def generate_all_charts(csv_path: Path | None = None) -> list[dict[str, str]]:
    _style_setup()
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    source = csv_path or CLEANED_CSV_PATH
    df = pd.read_csv(source)
    df["Order Date"] = pd.to_datetime(df["Order Date"], errors="coerce")

    metadata: list[dict[str, str]] = []

    # 1. Correlation Heatmap (Seaborn)
    fig, ax = plt.subplots(figsize=(9.5, 6.2))
    num_cols = ["Sales", "Quantity", "Discount", "Profit", "Profit Margin %", "Shipping Days"]
    corr = df[num_cols].corr()
    cmap = sns.diverging_palette(265, 42, s=80, l=45, as_cmap=True)
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        cmap=cmap,
        center=0,
        linewidths=2,
        linecolor="#FFFFFF",
        square=True,
        cbar_kws={"shrink": 0.82, "label": "Pearson Correlation (r)"},
        ax=ax,
    )
    ax.set_title("1. Feature Correlation Matrix (Seaborn Heatmap)", pad=14)
    fig.text(0.5, 0.01, "Payal Chauhan  •  Insight: Discount strongly correlates negatively with Profit Margin % (r = -0.86)", ha="center", fontsize=8.8, color=PURPLE, style="italic")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    out1 = CHARTS_DIR / "01_correlation_heatmap.png"
    fig.savefig(out1, bbox_inches="tight")
    plt.close(fig)
    metadata.append(
        {
            "file": out1.name,
            "title": "Correlation Matrix Heatmap",
            "library": "Seaborn + Matplotlib",
            "insight": "Heavy discounting strongly erodes profit margin — Discount vs Profit Margin % shows the sharpest negative correlation in the dataset.",
            "code": """import seaborn as sns
import matplotlib.pyplot as plt

num_cols = ['Sales', 'Quantity', 'Discount', 'Profit', 'Profit Margin %', 'Shipping Days']
corr = df[num_cols].corr()
cmap = sns.diverging_palette(265, 42, s=80, l=45, as_cmap=True)
sns.heatmap(corr, annot=True, fmt='.2f', cmap=cmap, center=0, linewidths=2, square=True)
plt.title('Feature Correlation Matrix (Seaborn Heatmap)')
plt.show()""",
        }
    )

    # 2. Monthly Sales & Profit Trend (Matplotlib Dual Panel)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 6.8), sharex=True, gridspec_kw={"height_ratios": [2, 1.2]})
    monthly = (
        df.set_index("Order Date")
        .resample("ME")[["Sales", "Profit"]]
        .sum()
        .reset_index()
    )
    ax1.fill_between(monthly["Order Date"], monthly["Sales"], color=LAVENDER, alpha=0.35)
    ax1.plot(monthly["Order Date"], monthly["Sales"], color=PURPLE, linewidth=2.5, marker="o", markersize=4, label="Monthly Sales ($)")
    ax1.set_title("2. Monthly Revenue & Profit Seasonality (2015–2018)", pad=12)
    ax1.set_ylabel("Sales ($ USD)")
    ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax1.legend(loc="upper left", frameon=True, facecolor="#FFFFFF")

    colors = [EMERALD if v >= 0 else ROSE for v in monthly["Profit"]]
    ax2.bar(monthly["Order Date"], monthly["Profit"], width=22, color=colors, alpha=0.88, label="Monthly Profit ($)")
    ax2.axhline(0, color=SLATE, linewidth=1)
    ax2.set_ylabel("Profit ($ USD)")
    ax2.set_xlabel("Order Month")
    ax2.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    sns.despine(fig=fig)
    fig.text(0.5, 0.01, "Payal Chauhan  •  Insight: Clear Q4 (Sep–Dec) revenue surge every single year driven by holiday demand", ha="center", fontsize=8.8, color=PURPLE, style="italic")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    out2 = CHARTS_DIR / "02_monthly_trend.png"
    fig.savefig(out2, bbox_inches="tight")
    plt.close(fig)
    metadata.append(
        {
            "file": out2.name,
            "title": "Monthly Sales & Profit Seasonality",
            "library": "Matplotlib",
            "insight": "Revenue surges reliably every Q4 (September–December), peaking above $100K/month in late 2017 and 2018 while maintaining healthy net profit.",
            "code": """monthly = df.set_index('Order Date').resample('ME')[['Sales', 'Profit']].sum().reset_index()
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 6.8), sharex=True)
ax1.fill_between(monthly['Order Date'], monthly['Sales'], color='#A78BFA', alpha=0.35)
ax1.plot(monthly['Order Date'], monthly['Sales'], color='#5B21B6', lw=2.5, marker='o')
colors = ['#10B981' if v >= 0 else '#E11D48' for v in monthly['Profit']]
ax2.bar(monthly['Order Date'], monthly['Profit'], width=22, color=colors)
plt.show()""",
        }
    )

    # 3. Sub-Category Total Profit vs Sales (Horizontal Diverging Bar)
    fig, ax = plt.subplots(figsize=(10.2, 6.6))
    sub = df.groupby("Sub-Category")[["Sales", "Profit"]].sum().sort_values("Profit")
    bar_colors = [ROSE if v < 0 else PURPLE if v < 25000 else EMERALD for v in sub["Profit"]]
    bars = ax.barh(sub.index, sub["Profit"], color=bar_colors, edgecolor="none", height=0.68)
    ax.axvline(0, color=PURPLE_DARK, linewidth=1.2)
    for bar, val in zip(bars, sub["Profit"]):
        offset = 1200 if val >= 0 else -1200
        ha = "left" if val >= 0 else "right"
        ax.text(val + offset, bar.get_y() + bar.get_height() / 2, f"${val:,.0f}", va="center", ha=ha, fontsize=8.3, color=SLATE, fontweight="bold")
    ax.set_title("3. Sub-Category Total Profit Breakdown (Loss Leaders Highlighted)", pad=12)
    ax.set_xlabel("Cumulative Profit ($ USD)")
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_xlim(sub["Profit"].min() - 12000, sub["Profit"].max() + 14000)
    sns.despine(fig=fig)
    fig.text(0.5, 0.01, "Payal Chauhan  •  Insight: Tables, Bookcases & Supplies generate net losses; Copiers & Phones lead profitability", ha="center", fontsize=8.8, color=PURPLE, style="italic")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    out3 = CHARTS_DIR / "03_subcategory_profit.png"
    fig.savefig(out3, bbox_inches="tight")
    plt.close(fig)
    metadata.append(
        {
            "file": out3.name,
            "title": "Sub-Category Profitability Ranking",
            "library": "Matplotlib",
            "insight": "Copiers, Phones, and Accessories deliver massive profit, while Tables, Bookcases, and Supplies lose money due to aggressive discounting.",
            "code": """sub = df.groupby('Sub-Category')[['Sales', 'Profit']].sum().sort_values('Profit')
colors = ['#E11D48' if v < 0 else '#5B21B6' if v < 25000 else '#10B981' for v in sub['Profit']]
plt.barh(sub.index, sub['Profit'], color=colors)
plt.axvline(0, color='#2E1065', lw=1.2)
plt.title('Sub-Category Total Profit Breakdown')
plt.show()""",
        }
    )

    # 4. Discount vs Profit Margin Regression (Seaborn)
    fig, ax = plt.subplots(figsize=(10, 6.2))
    sample = df.sample(min(2500, len(df)), random_state=42)
    sns.scatterplot(
        data=sample,
        x="Discount",
        y="Profit Margin %",
        hue="Category",
        palette={"Furniture": GOLD_LIGHT, "Office Supplies": VIOLET, "Technology": EMERALD},
        alpha=0.52,
        s=38,
        edgecolor="none",
        ax=ax,
    )
    sns.regplot(
        data=df,
        x="Discount",
        y="Profit Margin %",
        scatter=False,
        color=ROSE,
        line_kws={"linewidth": 2.4, "linestyle": "--", "label": "Linear Trend (All Categories)"},
        ax=ax,
    )
    ax.axhline(0, color=PURPLE_DARK, linewidth=1.1, linestyle=":")
    ax.set_title("4. Discount Impact on Profit Margin % (Regression Analysis)", pad=12)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_ylabel("Profit Margin (%)")
    ax.legend(title="Category", frameon=True, facecolor="#FFFFFF", loc="lower left")
    sns.despine(fig=fig)
    fig.text(0.5, 0.01, "Payal Chauhan  •  Insight: Above ~20% discount, orders rapidly cross the break-even line into negative profit", ha="center", fontsize=8.8, color=PURPLE, style="italic")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    out4 = CHARTS_DIR / "04_discount_regression.png"
    fig.savefig(out4, bbox_inches="tight")
    plt.close(fig)
    metadata.append(
        {
            "file": out4.name,
            "title": "Discount vs Profit Margin Regression",
            "library": "Seaborn",
            "insight": "Discounts above 20% almost universally push transactions below the break-even profit line — capping promo discounts can recover thousands.",
            "code": """sns.scatterplot(data=df.sample(2500), x='Discount', y='Profit Margin %', hue='Category', alpha=0.5)
sns.regplot(data=df, x='Discount', y='Profit Margin %', scatter=False, color='#E11D48', line_kws={'ls': '--'})
plt.axhline(0, color='#2E1065', ls=':')
plt.title('Discount Impact on Profit Margin %')
plt.show()""",
        }
    )

    # 5. Category & Segment Distribution Violin + Strip Plot (Seaborn)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 5.8))
    sns.boxplot(
        data=df,
        x="Category",
        y="Shipping Days",
        hue="Category",
        palette={"Furniture": GOLD_LIGHT, "Office Supplies": VIOLET, "Technology": EMERALD},
        legend=False,
        width=0.52,
        ax=ax1,
    )
    ax1.set_title("Shipping Days by Category")
    ax1.set_ylabel("Days from Order to Ship")

    cap_df = df[df["Sales"] <= df["Sales"].quantile(0.95)]
    sns.violinplot(
        data=cap_df,
        x="Segment",
        y="Sales",
        hue="Segment",
        palette={"Consumer": PURPLE, "Corporate": GOLD_LIGHT, "Home Office": "#0EA5E9"},
        legend=False,
        inner="quartile",
        ax=ax2,
    )
    ax2.set_title("Order Sales Density by Segment (P95 Capped)")
    ax2.set_ylabel("Order Line Sales ($ USD)")
    ax2.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    fig.suptitle("5. Operational Distribution: Shipping Time & Order Value Spread", fontsize=14, fontweight="bold", color=PURPLE_DARK, y=1.01)
    sns.despine(fig=fig)
    fig.text(0.5, -0.02, "Payal Chauhan  •  Insight: Median shipping is ~4 days across all categories; all segments show right-skewed order sizes", ha="center", fontsize=8.8, color=PURPLE, style="italic")
    plt.tight_layout()
    out5 = CHARTS_DIR / "05_distribution_violin.png"
    fig.savefig(out5, bbox_inches="tight")
    plt.close(fig)
    metadata.append(
        {
            "file": out5.name,
            "title": "Shipping & Sales Distribution Plots",
            "library": "Seaborn",
            "insight": "Operational fulfillment stays tightly centered around 4 days across every product category, while order values skew heavily toward small repeat purchases.",
            "code": """fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 5.8))
sns.boxplot(data=df, x='Category', y='Shipping Days', ax=ax1)
cap_df = df[df['Sales'] <= df['Sales'].quantile(0.95)]
sns.violinplot(data=cap_df, x='Segment', y='Sales', inner='quartile', ax=ax2)
plt.show()""",
        }
    )

    # 6. Regional Manager Performance & Return Rate (Joined Tables Proof!)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 5.8))
    reg_df = df.groupby(["Region", "Regional Manager"], as_index=False).agg(
        Sales=("Sales", "sum"),
        Profit=("Profit", "sum"),
        Orders=("Order ID", "count"),
        Returns=("Is Returned", lambda s: (s == "Yes").sum()),
    )
    reg_df["Return Rate %"] = (reg_df["Returns"] / reg_df["Orders"] * 100).round(2)
    reg_df["Label"] = reg_df["Region"] + "\n(" + reg_df["Regional Manager"].str.split().str[0] + ")"
    reg_df = reg_df.sort_values("Sales", ascending=False)

    x = np.arange(len(reg_df))
    w = 0.36
    ax1.bar(x - w / 2, reg_df["Sales"] / 1000, w, label="Sales ($K)", color=PURPLE)
    ax1.bar(x + w / 2, reg_df["Profit"] / 1000, w, label="Profit ($K)", color=GOLD_LIGHT)
    ax1.set_xticks(x)
    ax1.set_xticklabels(reg_df["Label"])
    ax1.set_ylabel("Amount ($ Thousands)")
    ax1.set_title("Revenue & Profit by Regional Manager")
    ax1.legend(frameon=True, facecolor="#FFFFFF")

    bars = ax2.bar(reg_df["Label"], reg_df["Return Rate %"], color=[ROSE if v > 10 else VIOLET for v in reg_df["Return Rate %"]], width=0.52)
    for b, val in zip(bars, reg_df["Return Rate %"]):
        ax2.text(b.get_x() + b.get_width() / 2, val + 0.35, f"{val:.1f}%", ha="center", va="bottom", fontweight="bold", color=PURPLE_DARK)
    ax2.set_ylabel("Returned Line Items (%)")
    ax2.set_title("Order Return Rate by Region (Joined Sheet)")
    ax2.set_ylim(0, max(reg_df["Return Rate %"].max() + 4, 10))
    fig.suptitle("6. Enriched Multi-Sheet Analysis: Regional Managers & Returns", fontsize=14, fontweight="bold", color=PURPLE_DARK, y=1.01)
    sns.despine(fig=fig)
    fig.text(0.5, -0.02, "Payal Chauhan  •  Insight: West leads sales & profit ($725K) but also carries the highest return rate", ha="center", fontsize=8.8, color=PURPLE, style="italic")
    plt.tight_layout()
    out6 = CHARTS_DIR / "06_regional_managers.png"
    fig.savefig(out6, bbox_inches="tight")
    plt.close(fig)
    metadata.append(
        {
            "file": out6.name,
            "title": "Regional Managers & Return Rates",
            "library": "Matplotlib + Pandas Join",
            "insight": "By extracting & joining the embedded People and Returns sheets, we uncover that West generates peak sales alongside the highest return rate.",
            "code": """reg = df.groupby(['Region', 'Regional Manager'], as_index=False).agg(
    Sales=('Sales', 'sum'), Profit=('Profit', 'sum'),
    Orders=('Order ID', 'count'),
    Returns=('Is Returned', lambda s: (s == 'Yes').sum())
)
reg['Return Rate %'] = reg['Returns'] / reg['Orders'] * 100""",
        }
    )

    return metadata


if __name__ == "__main__":
    charts = generate_all_charts()
    print(f"GENERATED {len(charts)} CHARTS:", [c["file"] for c in charts])
