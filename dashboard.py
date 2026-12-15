import streamlit as st
import pandas as pd
import plotly.express as px
import subprocess
import sys
import os
from pathlib import Path
import re
from datetime import datetime
import hmac
from streamlit.errors import StreamlitSecretNotFoundError

st.set_page_config(
    page_title="Financial Analysis Dashboard",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)


def require_login() -> None:
    try:
        auth = st.secrets["auth"]
    except (KeyError, StreamlitSecretNotFoundError):
        st.error(
            "Authentication is not configured. Add an [auth] section to "
            ".streamlit/secrets.toml; see the example file."
        )
        st.stop()

    username_secret = str(auth.get("username", ""))
    password_secret = str(auth.get("password", ""))
    if not username_secret or not password_secret:
        st.error("Set non-empty auth.username and auth.password secrets.")
        st.stop()

    if st.session_state.get("authenticated"):
        if st.sidebar.button("Log out"):
            st.session_state.pop("authenticated", None)
            st.rerun()
        return

    st.title("Bank Analysis Dashboard")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")

    if submitted:
        valid_username = hmac.compare_digest(
            username.encode("utf-8"), username_secret.encode("utf-8")
        )
        valid_password = hmac.compare_digest(
            password.encode("utf-8"), password_secret.encode("utf-8")
        )
        if valid_username and valid_password:
            st.session_state.authenticated = True
            st.rerun()
        st.error("Invalid username or password.")
    st.stop()


require_login()

# ========================== SIDEBAR FILTERS ==========================
st.sidebar.title("🔎 Data Control & Filters")

# ETL Refresh Trigger
if st.sidebar.button("🔄 Run ETL Pipeline & Refresh"):
    with st.spinner("Executing pipeline cleaning tasks..."):
        try:
            # Runs the pipeline script using the current Python environment
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("etl_pipeline.py"))],
                capture_output=True,
                text=True,
                check=True,
                cwd=Path(__file__).parent,
            )
            st.sidebar.success(result.stdout.strip() or "Pipeline completed.")
            
            # Vital: Clear the old cached data out of memory and rerun the UI
            st.cache_data.clear()
            st.rerun()
            
        except subprocess.CalledProcessError as e:
            st.sidebar.error(
                f"Pipeline failed: {(e.stderr or e.stdout or str(e)).strip()}"
            )
            st.stop()

if st.sidebar.button("🧹 Reset All View Filters"):
    for key in (
        "year_filter",
        "category_filter",
        "month_filter",
        "vendor_filter",
        "vendor_table",
    ):
        st.session_state.pop(key, None)
    st.rerun()

# ========================== DATA LOADING ==========================
@st.cache_data(ttl=3600)
def load_data():
    output_path = Path(
        os.environ.get("BANK_DATA_DIR", Path.home() / "bank-analysis-data")
    ).expanduser() / "all_trans.csv"

    if not output_path.exists():
        st.error(f"Data file not found: {output_path}")
        st.stop()

    try:
        df = pd.read_csv(output_path)

        required_cols = [
            "transaction_date",
            "$ Amount",
            "Category",
            "Vendor",
            "Allocation",
            "Credit Debit Indicator",
        ]
        missing = [c for c in required_cols if c not in df.columns]
        if missing:
            st.error(f"Missing required columns: {missing}")
            st.stop()

        df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce")
        df["$ Amount"] = pd.to_numeric(df["$ Amount"], errors="coerce")
        df = df.dropna(subset=["transaction_date", "$ Amount"]).copy()
        df["Year"] = df["transaction_date"].dt.year
        df["Month"] = df["transaction_date"].dt.strftime("%b")
        return df

    except (OSError, ValueError, UnicodeDecodeError) as e:
        st.error(f"Failed to load data: {e}")
        st.stop()

df = load_data()

# ========================== SIDEBAR FILTERS ==========================
st.sidebar.title("🔎 Filters")

if st.sidebar.button("🔄 Reset All Filters"):
    for key in (
        "year_filter",
        "category_filter",
        "month_filter",
        "vendor_filter",
        "vendor_table",
    ):
        st.session_state.pop(key, None)
    st.rerun()

# ---------- Sidebar ----------
years      = sorted(df["Year"].dropna().unique())
categories = sorted(df["Category"].dropna().unique())
month      = sorted(df["Month"].dropna().unique())
vendors    = sorted(df["Vendor"].dropna().unique())

current_year = datetime.now().year          
default_year = [current_year] if current_year in years else []

col1, = st.sidebar.columns(1)
with col1:
    year_filter = st.multiselect("Year", years, default=default_year,
                                 help="Leave empty to show all years",
                                 key="year_filter")
    
category_filter = st.sidebar.multiselect("Category", categories, default=[],
                                      help="Leave empty to show all categories",
                                      key="category_filter")

month_filter = st.sidebar.multiselect("Month", month, default=[],
                                      help="Leave empty to show all months",
                                      key="month_filter")

vendor_filter = st.sidebar.multiselect("Vendor", vendors, default=[],
                                       help="Leave empty to show all vendors",
                                       key="vendor_filter")

# ---------- One filter pass ----------
mask = pd.Series(True, index=df.index)       

if year_filter:
    mask &= df["Year"].isin(year_filter)
if category_filter:
    mask &= df["Category"].isin(category_filter)
if month_filter:
    mask &= df["Month"].isin(month_filter)
if vendor_filter:
    mask &= df["Vendor"].isin(vendor_filter)

filtered = df.loc[mask].copy()

# ---------- Month ordering for display ----------
month_order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
filtered["Month"] = pd.Categorical(filtered["Month"],
                                   categories=month_order, ordered=True)

# ========================== MAIN APP ==========================
st.title("💰 Spend Dashboard")

INCOME_ALLOC  = {"Paychecks/Salary"}         
income_mask = filtered["Category"].str.strip().str.casefold().isin(
    {c.casefold() for c in INCOME_ALLOC})

INCOME_CATEGORY_FALLBACK = {"Paychecks/Salary"}
INCOME_VENDOR_PATTERN  = r"(?i)payroll|direct\s*dep|salary"
TRANSFER_ALLOC  = {"Transfer", "Internal", "Credit Card Payment"}

EXPENSE_ALLOCATIONS = {
    "💸 Expenses — Cost of Living", "🍽️ Lifestyle & Personal"}
expense_mask = (
    filtered["Allocation"].fillna("").str.strip().isin(EXPENSE_ALLOCATIONS))

kpi1, kpi2, kpi3, kpi4 = st.columns(4)

def fmt_currency(val: float) -> str:
    sign = "-" if val < 0 else ""
    return f"{sign}${abs(val):,.2f}"

with kpi1:
    total_income = filtered.loc[income_mask, "$ Amount"].sum()
    st.metric("Total Income", fmt_currency(total_income))

with kpi2:
    total_exp = filtered.loc[expense_mask, "$ Amount"].abs().sum()
    st.metric("Total Expenses", fmt_currency(total_exp))

with kpi3:
    net = total_income - total_exp
    st.metric("Net Cash Flow", fmt_currency(net))

with kpi4:
    current_month_num = datetime.now().month
    completed_months = month_order[:current_month_num]
    ty_year = int(max(year_filter)) if year_filter else datetime.now().year
    ly_year = ty_year - 1

    base_ty = df[df["Year"] == ty_year]
    base_ly = df[df["Year"] == ly_year]

    if ty_year == datetime.now().year and "Month" in df.columns:
        base_ty = base_ty[base_ty["Month"].isin(completed_months)]
        base_ly = base_ly[base_ly["Month"].isin(completed_months)]

    def get_net(slice_df: pd.DataFrame) -> float:
        alloc = slice_df["Allocation"].fillna("").str.strip()
      
        inc_m = (
            slice_df["Category"].isin(INCOME_CATEGORY_FALLBACK)
            | slice_df["Vendor"].fillna("").str.contains(INCOME_VENDOR_PATTERN, regex=True)
        ) & (~alloc.isin(TRANSFER_ALLOC))
        
        exp_m = alloc.isin(EXPENSE_ALLOCATIONS)
        
        return slice_df.loc[inc_m, "$ Amount"].sum() - slice_df.loc[exp_m, "$ Amount"].abs().sum()

    ty_net_yoy = get_net(base_ty)
    ly_net     = get_net(base_ly)

    yoy_growth = ty_net_yoy - ly_net
    has_ly     = not base_ly.empty

    if has_ly and ly_net != 0:
        pct_change = yoy_growth / abs(ly_net) * 100
        delta_str = f"{pct_change:+.2f}%"
    else:
        delta_str = None

    st.metric(
        label=f"YoY Net Growth ({ly_year} → {ty_year})",
        value=fmt_currency(yoy_growth) if has_ly else "—",
        delta=delta_str,
        help=(
            f"{ly_year}: {fmt_currency(ly_net)} → {ty_year}: {fmt_currency(ty_net_yoy)}"
            if has_ly
            else f"No {ly_year} data to compare against"
        ),
    )

st.markdown("---")

# Tabs
tab1, tab2 = st.tabs(["📊 Reports & Summaries", "📈 Visual Analytics"])

# =========================================================================
# Tab 1: Monthly Income vs. Expenses Summary  (dynamic)
# =========================================================================
with tab1:
    st.subheader("Monthly Income vs. Expenses Summary")

    selected_years = sorted({int(y) for y in year_filter})

    if not selected_years:
        st.info("Select at least one year to view the monthly summary.")
    else:
        inc_monthly = (
            filtered.loc[income_mask]
            .groupby(["Year", "Month"], observed=False)["$ Amount"]
            .sum()
            .unstack(fill_value=0)
            .reindex(index=selected_years, columns=month_order, fill_value=0)
        )

        exp_monthly = (
            filtered.loc[expense_mask]
            .groupby(["Year", "Month"], observed=False)["$ Amount"]
            .sum()
            .abs()
            .unstack(fill_value=0)
            .reindex(index=selected_years, columns=month_order, fill_value=0)
        )

        combined = pd.concat(
            {"Income": inc_monthly, "Expenses": exp_monthly},
            names=["Metric", "Year"],
        ).swaplevel().sort_index(level="Year")

        combined = combined.reindex(["Income", "Expenses"], level="Metric")
        combined["Annual Total"] = combined.sum(axis=1)

        totals = pd.DataFrame(
            [
                combined.xs("Income", level="Metric").sum(),
                combined.xs("Expenses", level="Metric").sum(),
            ],
            index=pd.MultiIndex.from_tuples(
                [("TOTAL", "Income"), ("TOTAL", "Expenses")],
                names=["Year", "Metric"],
            ),
        )

        inc_idx = pd.IndexSlice[:, "Income"]
        exp_idx = pd.IndexSlice[:, "Expenses"]

        inc_max = combined.loc[inc_idx, month_order].max().max() or 1
        exp_max = combined.loc[exp_idx, month_order].max().max() or 1

        styler = (
            combined.style.format(fmt_currency)
            .background_gradient(cmap="Greens", subset=(inc_idx, month_order), vmin=0, vmax=inc_max)
            .background_gradient(cmap="Reds",   subset=(exp_idx, month_order), vmin=0, vmax=exp_max)
            .set_properties(subset=["Annual Total"], **{"font-weight": "bold"})
            .concat(
                totals.style.format(fmt_currency).set_properties(
                    **{"font-weight": "bold", "border-top": "2px solid #888"}
                )
            )
        )

        # ---- baseline chart data (used when nothing is selected) ----
        base_chart_df = pd.DataFrame({
            "Income": inc_monthly.sum(axis=0),
            "Expenses": exp_monthly.sum(axis=0),
        }).reindex(month_order)
        base_chart_df.index = pd.CategoricalIndex(
            base_chart_df.index, categories=month_order, ordered=True
        )
        base_chart_df = base_chart_df.sort_index()

        # ---- reserve the chart slot right where the chart used to live ----
        chart_slot = st.empty()

        st.dataframe(styler, width="stretch")

        # ---------- Top Expenses (unchanged from your version) ----------
        filtered = filtered.copy()
        filtered["$ Amount"] = pd.to_numeric(
            filtered["$ Amount"].astype(str).str.replace(r"[\$,]", "", regex=True),
            errors="coerce",
        )
        expenses = filtered.loc[filtered["$ Amount"] > 0].copy()
        expenses = expenses.drop(columns=["Posting Date"], errors="ignore")

        expenses["transaction_date"] = pd.to_datetime(
            expenses["transaction_date"], errors="coerce"
        )

        EXCLUDE_VENDORS = [
            "transfer to credit card",
            "credit card payment received",
            "salary",
            "deposit loan proceeds",
            "transfer to loan",
            "deposit vaulted",
            "mobile deposit",
            "deposit gardians of nash direct dep",
        ]

        pattern = "|".join(map(re.escape, EXCLUDE_VENDORS))
        before = len(expenses)
        expenses = expenses[
            ~expenses["Vendor"].fillna("").str.lower().str.contains(pattern, regex=True, na=False)
        ].copy()

        total_expenses = expenses["$ Amount"].sum()
        denom_total = total_expenses if total_expenses else pd.NA
        st.caption(f"Excluded {before - len(expenses)} income/transfer rows from expense totals")

        col_v, col_c = st.columns(2)

        with col_v:
            st.subheader("Top 20 Vendors")
            
            filtered_expenses = expenses[
                expenses["Credit Debit Indicator"].isin(["Debit", "Credit"])
            ].copy()
            
            filtered_expenses["Net Amount"] = filtered_expenses["$ Amount"].where(
                filtered_expenses["Credit Debit Indicator"] == "Debit",
                -filtered_expenses["$ Amount"]
            )
            
            top_vendors = (
                filtered_expenses.groupby("Vendor")["Net Amount"]
                .sum()
                .sort_values(ascending=False)
                .head(40)
                .to_frame(name="$ Amount")
            )
            top_vendors["% of Expenses"] = (top_vendors["$ Amount"] / denom_total) * 100
            
            vendor_selection = st.dataframe(
                top_vendors.style.format({"$ Amount": "${:,.2f}", "% of Expenses": "{:.1f}%"}),
                use_container_width=True,
                on_select="rerun",
                selection_mode="single-row",
                key="vendor_table",
            )


        selected_vendor = None
        selected_rows = vendor_selection.selection.rows
        if selected_rows and selected_rows[0] < len(top_vendors):
            selected_vendor = top_vendors.index[selected_rows[0]]
            filtered_expenses = expenses[expenses["Vendor"] == selected_vendor]
            cat_header = f"Categories for {selected_vendor}"
            cat_denominator = filtered_expenses["$ Amount"].sum() or pd.NA
        else:
            selected_rows = []
            filtered_expenses = expenses
            cat_header = "Top 10 Categories"
            cat_denominator = denom_total

        with col_c:
            st.subheader(cat_header)
            top_cats = (
                filtered_expenses.groupby("Category")["$ Amount"].sum()
                .sort_values(ascending=False).head(10).to_frame()
            )
            top_cats["% of Expenses"] = (top_cats["$ Amount"] / cat_denominator) * 100
            st.dataframe(
                top_cats.style.format({"$ Amount": "${:,.2f}", "% of Expenses": "{:.1f}%"}),
                use_container_width=True,
            )

        if selected_rows:
            st.subheader(f"Transactions: {selected_vendor}")
            df = filtered_expenses.sort_values("$ Amount", ascending=False)
            st.dataframe(
                df.style.format(
                    {"$ Amount": "${:,.2f}", "transaction_date": "{:%Y-%m-%d}"},
                    na_rep="",
                ),
                use_container_width=True,
                hide_index=True,
            )

        # ---------- fill the chart slot based on the selection ----------
        with chart_slot.container():
            if selected_vendor is not None:
                vendor_chart_df = (
                    filtered_expenses.groupby("Month", observed=False)["$ Amount"]
                    .sum().abs()
                    .reindex(month_order, fill_value=0)
                ).to_frame(name="Expenses")
                vendor_chart_df.index = pd.CategoricalIndex(
                    vendor_chart_df.index, categories=month_order, ordered=True
                )
                vendor_chart_df = vendor_chart_df.sort_index()

                st.caption(f"Monthly expenses — {selected_vendor} (click the vendor again to deselect)")
                st.bar_chart(vendor_chart_df, stack=False, color=["#c62828"])
            else:
                st.bar_chart(base_chart_df, stack=False, color=["#2e7d32", "#c62828"])


# ====================== TAB 2: VISUALS ======================
with tab2:
    st.header("Visual Trend Analytics")

    # Monthly Trend
    monthly_trend = (
        filtered.groupby(["Year", "Month"], observed=False)["$ Amount"]
        .sum()
        .reset_index()
    )
    fig_trend = px.line(
        monthly_trend, x="Month", y="$ Amount", color="Year",
        title="Monthly Net Cash Flow Trend",
        markers=True
    )
    st.plotly_chart(fig_trend,  width="stretch")

    # Cumulative Cash Position
    if not filtered.empty:
        cum_df = filtered.sort_values("transaction_date").copy()
        cum_df["Cumulative"] = cum_df["$ Amount"].cumsum()
        fig_cum = px.area(
            cum_df, x="transaction_date", y="Cumulative",
            title="Cumulative Cash Position Over Time"
        )
        st.plotly_chart(fig_cum,  width="stretch")

    exp = filtered[filtered["$ Amount"] < 0].copy()
    if not exp.empty:
        exp["Abs"] = exp["$ Amount"].abs()
        
        c1, c2 = st.columns(2)
        with c1:
            topv = exp.groupby("Vendor")["Abs"].sum().reset_index().nlargest(20, "Abs")
            st.plotly_chart(px.bar(topv, x="Vendor", y="Abs", title="Top 20 Vendors"), 
                           width='content')
        with c2:
            topc = exp.groupby("Category")["Abs"].sum().reset_index().nlargest(15, "Abs")
            st.plotly_chart(px.bar(topc, x="Category", y="Abs", title="Top Categories"), 
                          width='content')

            st.plotly_chart(px.treemap(exp, path=["Category", "Vendor"], values="Abs",
                                    title="Spending Treemap"), width='content')
