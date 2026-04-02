import streamlit as st
import pandas as pd
import sys
from pathlib import Path
from datetime import datetime, date

sys.path.insert(0, str(Path(__file__).parent / 'src'))
from database import get_daily_summary, get_recent_invoices, get_connection

st.set_page_config(
    page_title="Invoice RPA Bot",
    page_icon="🤖",
    layout="wide"
)

st.title("Invoice Processing RPA Bot")
st.caption("Automated invoice extraction, validation, and monitoring dashboard")

# ── Helper ────────────────────────────────────────────────────
def get_all_invoices() -> pd.DataFrame:
    sql = """
        SELECT invoice_number, vendor_name, invoice_date, total_amount,
               status, ocr_confidence, processing_time_seconds,
               error_details, source_file, processed_at
        FROM invoices
        ORDER BY processed_at DESC
    """
    with get_connection() as conn:
        return pd.read_sql(sql, conn)


def get_exception_invoices() -> pd.DataFrame:
    sql = """
        SELECT invoice_number, vendor_name, total_amount,
               error_details, source_file, processed_at
        FROM invoices
        WHERE status IN ('exception', 'error')
        ORDER BY processed_at DESC
    """
    with get_connection() as conn:
        return pd.read_sql(sql, conn)


# ── Load data ─────────────────────────────────────────────────
df = get_all_invoices()
summary = get_daily_summary()

# ── KPI Cards ─────────────────────────────────────────────────
st.subheader("Today's Summary")
col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("Total Processed", summary['total'])
with col2:
    st.metric("Passed", summary['passed'],
              delta=f"{(summary['passed']/summary['total']*100):.0f}%" if summary['total'] else "0%")
with col3:
    st.metric("Exceptions", summary['failed'],
              delta=f"-{(summary['failed']/summary['total']*100):.0f}%" if summary['total'] else "0%",
              delta_color="inverse")
with col4:
    st.metric("Total Amount", f"${summary['total_amount']:,.2f}")
with col5:
    st.metric("Avg Time/Invoice", f"{summary['avg_time_sec']:.2f}s",
              help="Manual baseline: ~480s (8 min). Bot: ~1.1s = 99.7% faster.")

st.divider()

# ── Charts row ────────────────────────────────────────────────
if not df.empty:
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Status Breakdown")
        status_counts = df['status'].value_counts().reset_index()
        status_counts.columns = ['Status', 'Count']
        st.bar_chart(status_counts.set_index('Status'))

    with col_right:
        st.subheader("OCR Confidence Distribution")
        if 'ocr_confidence' in df.columns:
            conf_df = df['ocr_confidence'].dropna()
            bins = pd.cut(conf_df, bins=10)
            bin_counts = bins.value_counts().sort_index()
            bin_counts.index = [f"{i.left:.0f}-{i.right:.0f}%" for i in bin_counts.index]
            st.bar_chart(bin_counts)

    st.divider()

# ── All invoices table ────────────────────────────────────────
st.subheader("All Invoices")

# Filter controls
col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    status_filter = st.selectbox("Filter by status", ["All", "processed", "exception", "error"])
with col_f2:
    vendor_filter = st.text_input("Filter by vendor", "")
with col_f3:
    search = st.text_input("Search invoice number", "")

filtered = df.copy()
if status_filter != "All":
    filtered = filtered[filtered['status'] == status_filter]
if vendor_filter:
    filtered = filtered[filtered['vendor_name'].str.contains(vendor_filter, case=False, na=False)]
if search:
    filtered = filtered[filtered['invoice_number'].str.contains(search, case=False, na=False)]

# Color-code status
def color_status(val):
    if val == 'processed':
        return 'background-color: #d4edda; color: #155724'
    elif val == 'exception':
        return 'background-color: #fff3cd; color: #856404'
    elif val == 'error':
        return 'background-color: #f8d7da; color: #721c24'
    return ''

display_cols = ['invoice_number', 'vendor_name', 'invoice_date',
                'total_amount', 'status', 'ocr_confidence',
                'processing_time_seconds', 'processed_at']

if not filtered.empty:
    styled = filtered[display_cols].style.map(color_status, subset=['status'])
    st.dataframe(styled, use_container_width=True, height=400)
    st.caption(f"Showing {len(filtered)} of {len(df)} invoices")
else:
    st.info("No invoices match the current filters.")

st.divider()

# ── Exception Queue ───────────────────────────────────────────
st.subheader("Exception Queue")
exceptions = get_exception_invoices()

if exceptions.empty:
    st.success("No exceptions — all invoices processed cleanly.")
else:
    st.warning(f"{len(exceptions)} invoice(s) require attention")
    for _, row in exceptions.iterrows():
        with st.expander(f"{row['source_file']}  |  {row['invoice_number']}  |  ${row['total_amount'] or 0:,.2f}"):
            st.write(f"**Vendor:** {row['vendor_name']}")
            st.write(f"**Errors:** {row['error_details']}")
            st.write(f"**Processed at:** {row['processed_at']}")
            st.write(f"**File:** `data/exceptions/{row['source_file']}`")

st.divider()

# ── Performance Stats ─────────────────────────────────────────
st.subheader("Performance Metrics")

if not df.empty:
    col_s1, col_s2, col_s3, col_s4 = st.columns(4)
    with col_s1:
        avg_conf = df['ocr_confidence'].mean()
        st.metric("Avg OCR Confidence", f"{avg_conf:.1f}%")
    with col_s2:
        pass_rate = len(df[df['status'] == 'processed']) / len(df) * 100
        st.metric("Pass Rate", f"{pass_rate:.1f}%")
    with col_s3:
        avg_time = df['processing_time_seconds'].mean()
        manual_time = 480  # 8 minutes in seconds
        reduction = (manual_time - avg_time) / manual_time * 100
        st.metric("Time Reduction vs Manual", f"{reduction:.1f}%")
    with col_s4:
        total_saved = len(df) * (manual_time - avg_time) / 60
        st.metric("Total Minutes Saved", f"{total_saved:.0f} min")

st.divider()
st.caption("Invoice RPA Bot | Built with Python, Tesseract OCR, PostgreSQL, Streamlit")

# ── Auto-refresh button ───────────────────────────────────────
if st.button("Refresh Data"):
    st.rerun()