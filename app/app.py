# app/app.py
# Banking Transaction Risk Intelligence (No sidebar, no filters)

import streamlit as st
import pandas as pd
import sqlite3
from pathlib import Path

# -----------------------------
# Page config
# -----------------------------
st.set_page_config(page_title="Banking Transaction Risk Intelligence", layout="wide")

# -----------------------------
# Theme / Styling (2 colors: Navy + Gold)
# -----------------------------
st.markdown(
    """
    <style>
      :root{
        --navy:#0B3D91;
        --gold:#D4AF37;
        --bg1: rgba(11,61,145,0.06);
        --bg2: rgba(212,175,55,0.07);
        --cardBorder: rgba(11,61,145,0.14);
        --muted: rgba(0,0,0,0.62);
      }

      .stApp {
        background: radial-gradient(1200px 600px at 15% 10%, var(--bg1), transparent),
                    radial-gradient(1200px 600px at 85% 0%, var(--bg2), transparent),
                    linear-gradient(180deg, rgba(255,255,255,0.65), rgba(255,255,255,0.65));
      }

      /* Header */
      .hdr{
        border-radius: 18px;
        padding: 18px 18px 14px 18px;
        background: linear-gradient(90deg, var(--navy), rgba(11,61,145,0.82));
        color: #fff;
        box-shadow: 0 10px 26px rgba(0,0,0,0.10);
        margin-bottom: 14px;
      }
      .hdr-title{
        font-size: 30px;
        font-weight: 750;
        line-height: 1.1;
        margin: 0;
        letter-spacing: 0.2px;
      }
      .hdr-sub{
        margin: 8px 0 0 0;
        font-size: 13.5px;
        opacity: 0.92;
      }
      .gold-rule{
        height: 4px;
        width: 82px;
        background: var(--gold);
        border-radius: 999px;
        margin-top: 12px;
      }

      /* KPI cards */
      .kpi{
        border-radius: 18px;
        padding: 16px 16px 14px 16px;
        background: rgba(255,255,255,0.92);
        border: 1px solid var(--cardBorder);
        box-shadow: 0 8px 22px rgba(0,0,0,0.06);
        height: 110px;
      }
      .kpi-label{
        color: var(--muted);
        font-size: 13px;
        font-weight: 600;
        margin: 0;
      }
      .kpi-value{
        color: #111;
        font-size: 28px;
        font-weight: 800;
        margin: 8px 0 0 0;
      }
      .kpi-accent{
        height: 3px;
        width: 56px;
        background: var(--gold);
        border-radius: 999px;
        margin-top: 10px;
      }

      /* Section headings */
      h2, h3 {
        color: var(--navy) !important;
      }

      /* Dataframe + plot containers spacing */
      .block-card{
        border-radius: 18px;
        padding: 14px 14px 10px 14px;
        background: rgba(255,255,255,0.92);
        border: 1px solid var(--cardBorder);
        box-shadow: 0 8px 22px rgba(0,0,0,0.06);
      }
    </style>

    <div class="hdr">
      <div class="hdr-title">Banking Transaction Risk Intelligence</div>
      <div class="hdr-sub">SQLite-backed dashboard • KPIs • Trends • Category Insights • Account Explorer • Data Quality</div>
      <div class="gold-rule"></div>
    </div>
    """,
    unsafe_allow_html=True,
)

# -----------------------------
# DB path
# -----------------------------
DB_PATH = Path(__file__).resolve().parents[1] / "db" / "banking.db"

def _connect():
    return sqlite3.connect(DB_PATH)

@st.cache_data(show_spinner=False)
def list_tables() -> pd.DataFrame:
    conn = _connect()
    df = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;", conn)
    conn.close()
    return df

@st.cache_data(show_spinner=False)
def read_table(table_name: str) -> pd.DataFrame:
    conn = _connect()
    df = pd.read_sql(f"SELECT * FROM {table_name};", conn)
    conn.close()
    return df

@st.cache_data(show_spinner=False)
def get_row_counts() -> pd.DataFrame:
    tbls = list_tables()["name"].tolist()
    rows = []
    conn = _connect()
    for t in tbls:
        c = pd.read_sql(f"SELECT COUNT(*) AS cnt FROM {t};", conn)["cnt"].iloc[0]
        rows.append({"table": t, "rows": int(c)})
    conn.close()
    return pd.DataFrame(rows).sort_values("rows", ascending=False)

@st.cache_data(show_spinner=False)
def sample_data_quality(limit: int = 50000):
    conn = _connect()
    sample = pd.read_sql(f"SELECT * FROM transactions_clean LIMIT {int(limit)};", conn)
    conn.close()
    missing = sample.isnull().sum().sort_values(ascending=False)
    top_missing = missing[missing > 0].head(15)
    return sample.shape[0], sample.shape[1], top_missing

# -----------------------------
# Pre-check
# -----------------------------
if not DB_PATH.exists():
    st.error(f"SQLite DB not found at: {DB_PATH}\n\nRun your notebook to create db/banking.db first.")
    st.stop()

required_tables = {"transactions_clean", "agg_daily", "agg_category", "agg_account", "agg_hour"}
have = set(list_tables()["name"].tolist())
missing = sorted(list(required_tables - have))
if missing:
    st.error(
        "These required tables are missing in your DB:\n"
        + "\n".join([f"- {t}" for t in missing])
        + "\n\nMake sure your notebook wrote them into SQLite."
    )
    st.stop()

# -----------------------------
# Load aggregates
# -----------------------------
agg_daily = read_table("agg_daily")
agg_category = read_table("agg_category")
agg_account = read_table("agg_account")
agg_hour = read_table("agg_hour")

# Parse date column
if "date" in agg_daily.columns:
    agg_daily["date"] = pd.to_datetime(agg_daily["date"], errors="coerce")

# -----------------------------
# KPIs (rendered as HTML cards to avoid the “white bars” look)
# -----------------------------
total_txns = int(agg_daily["txn_count"].sum()) if "txn_count" in agg_daily.columns else 0
total_amount = float(agg_daily["total_amount"].sum()) if "total_amount" in agg_daily.columns else 0.0
unique_accounts = int(agg_account.shape[0])

c1, c2, c3 = st.columns(3)

def kpi_card(label: str, value: str) -> str:
    return f"""
    <div class="kpi">
      <p class="kpi-label">{label}</p>
      <p class="kpi-value">{value}</p>
      <div class="kpi-accent"></div>
    </div>
    """

with c1:
    st.markdown(kpi_card("Total Transactions", f"{total_txns:,}"), unsafe_allow_html=True)
with c2:
    st.markdown(kpi_card("Total Amount", f"{total_amount:,.2f}"), unsafe_allow_html=True)
with c3:
    st.markdown(kpi_card("Unique Accounts", f"{unique_accounts:,}"), unsafe_allow_html=True)

st.write("")  # spacing

# -----------------------------
# Tabs
# -----------------------------
tabs = st.tabs(["📈 Trends", "🏷️ Categories", "👤 Account Explorer", "🗄️ Database", "✅ Data Quality"])

# -----------------------------
# Tab 1: Trends
# -----------------------------
with tabs[0]:
    st.subheader("Trends")

    left, right = st.columns(2)

    with left:
        st.markdown('<div class="block-card">', unsafe_allow_html=True)
        st.markdown("### Daily Total Amount")
        if not agg_daily.empty and "total_amount" in agg_daily.columns:
            st.line_chart(agg_daily.set_index("date")["total_amount"])
        else:
            st.info("No daily amount data available.")
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown('<div class="block-card">', unsafe_allow_html=True)
        st.markdown("### Daily Transaction Count")
        if not agg_daily.empty and "txn_count" in agg_daily.columns:
            st.line_chart(agg_daily.set_index("date")["txn_count"])
        else:
            st.info("No daily count data available.")
        st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="block-card">', unsafe_allow_html=True)
    st.markdown("### Hourly Transaction Pattern (Count)")
    if not agg_hour.empty and "hour" in agg_hour.columns and "txn_count" in agg_hour.columns:
        hour_df = agg_hour.sort_values("hour").set_index("hour")["txn_count"]
        st.bar_chart(hour_df)
    else:
        st.info("No hourly data available.")
    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Tab 2: Categories
# -----------------------------
with tabs[1]:
    st.subheader("Category Insights")
    top_n = st.slider("Top N categories", 5, 50, 15)

    cat_view = agg_category.copy()
    if "merchantCategoryCode" in cat_view.columns:
        cat_view["merchantCategoryCode"] = cat_view["merchantCategoryCode"].astype(str)

    if "total_amount" in cat_view.columns:
        cat_view = cat_view.sort_values("total_amount", ascending=False).head(top_n)

    left, right = st.columns(2)

    with left:
        st.markdown('<div class="block-card">', unsafe_allow_html=True)
        st.markdown("### Top Categories by Total Amount")
        if not cat_view.empty and "total_amount" in cat_view.columns:
            st.bar_chart(cat_view.set_index("merchantCategoryCode")["total_amount"])
        else:
            st.info("No category amount data available.")
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown('<div class="block-card">', unsafe_allow_html=True)
        st.markdown("### Top Categories by Transaction Count")
        if not cat_view.empty and "txn_count" in cat_view.columns:
            st.bar_chart(cat_view.set_index("merchantCategoryCode")["txn_count"])
        else:
            st.info("No category count data available.")
        st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="block-card">', unsafe_allow_html=True)
    st.markdown("### Category Table")
    st.dataframe(cat_view, use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Tab 3: Account Explorer
# -----------------------------
with tabs[2]:
    st.subheader("Account Explorer")
    st.caption("Shows the most recent 500 transactions for the selected account.")

    top_accounts = agg_account.head(300)["accountNumber"].astype(str).tolist()
    selected_account = st.selectbox("Select an account (top 300 by total amount)", top_accounts)

    if selected_account:
        conn = _connect()
        tx = pd.read_sql(
            """
            SELECT transactionDateTime, transactionAmount, merchantCategoryCode, merchantName,
                   acqCountry, transactionType, cardPresent
            FROM transactions_clean
            WHERE accountNumber = ?
            ORDER BY transactionDateTime DESC
            LIMIT 500;
            """,
            conn,
            params=(selected_account,),
        )
        conn.close()

        if tx.empty:
            st.warning("No transactions found for this account.")
        else:
            tx["transactionDateTime"] = pd.to_datetime(tx["transactionDateTime"], errors="coerce")
            tx["merchantCategoryCode"] = tx["merchantCategoryCode"].astype(str)

            a1, a2, a3 = st.columns(3)
            with a1:
                st.markdown(kpi_card("Transactions (loaded)", f"{len(tx):,}"), unsafe_allow_html=True)
            with a2:
                st.markdown(kpi_card("Total Amount (loaded)", f"{tx['transactionAmount'].sum():,.2f}"), unsafe_allow_html=True)
            with a3:
                st.markdown(kpi_card("Avg Amount (loaded)", f"{tx['transactionAmount'].mean():,.2f}"), unsafe_allow_html=True)

            st.write("")
            left, right = st.columns(2)

            with left:
                st.markdown('<div class="block-card">', unsafe_allow_html=True)
                st.markdown("### Customer Spend Trend ")
                trend = (
                    tx.dropna(subset=["transactionDateTime"])
                      .sort_values("transactionDateTime")
                      .set_index("transactionDateTime")["transactionAmount"]
                )
                st.line_chart(trend)
                st.markdown("</div>", unsafe_allow_html=True)

            with right:
                st.markdown('<div class="block-card">', unsafe_allow_html=True)
                st.markdown("### Customer Top Spending Categories")
                top_cat = tx["merchantCategoryCode"].value_counts().head(10)
                st.bar_chart(top_cat)
                st.markdown("</div>", unsafe_allow_html=True)

            st.write("")
            st.markdown('<div class="block-card">', unsafe_allow_html=True)
            st.markdown("### Recent Transactions (Last 500)")
            st.dataframe(tx, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Tab 4: Database
# -----------------------------
with tabs[3]:
    st.subheader("Database")
    st.write("DB Path:", str(DB_PATH))

    left, right = st.columns(2)
    with left:
        st.markdown('<div class="block-card">', unsafe_allow_html=True)
        st.markdown("### Tables")
        st.dataframe(list_tables(), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown('<div class="block-card">', unsafe_allow_html=True)
        st.markdown("### Row Counts")
        st.dataframe(get_row_counts(), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Tab 5: Data Quality
# -----------------------------
with tabs[4]:
    st.subheader("Data Quality")
    st.caption("Quick sample check for missing values (keeps it fast for large datasets).")

    sample_limit = st.slider("Sample rows to check", 10_000, 100_000, 50_000, step=10_000)

    sample_rows, sample_cols, top_missing = sample_data_quality(limit=sample_limit)

    st.markdown('<div class="block-card">', unsafe_allow_html=True)
    st.write(f"Sample checked: **{sample_rows:,} rows** × **{sample_cols:,} columns**")

    if top_missing.empty:
        st.success("No missing values found in the sampled rows.")
    else:
        st.markdown("### Top Missing Columns (in sample)")
        st.dataframe(top_missing.rename("missing_count"), use_container_width=True)

    st.markdown("</div>", unsafe_allow_html=True)