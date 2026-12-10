"""Shared paths, business assumptions and chart style used by every step."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
DB = PROCESSED / "loans.db"  # SQLite database built by step 1
CHARTS = ROOT / "outputs" / "charts"
TABLES = ROOT / "outputs" / "tables"

# ---- Business assumptions (change these and re-run to test sensitivity) ----
CAPACITY_SHARE = 0.20       # collectors can work only 20% of written-off accounts
COST_PER_ACCOUNT = 30.0     # $ cost to work one account (calls, letters, agent time)
RECOVERY_WINDOW_MONTHS = 12 # judge recovery only on loans written off >= 12 months ago
SNAPSHOT_DATE = "2019-03-01"  # last month in the dataset

BLUE, ORANGE, GREY = "#1f4e79", "#e8731c", "#9aa5b1"

plt.rcParams.update({
    "figure.figsize": (9, 5),
    "figure.dpi": 120,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.titlesize": 13,
    "font.size": 11,
})


def save_chart(fig, name):
    fig.tight_layout()
    fig.savefig(CHARTS / f"{name}.png", bbox_inches="tight")
    plt.close(fig)


def money(x):
    """$1,234,567 -> '$1.2M'"""
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(x) >= div:
            return f"${x / div:.1f}{unit}"
    return f"${x:,.0f}"
