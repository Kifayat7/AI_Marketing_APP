import io
from datetime import timedelta
import pandas as pd
import plotly.express as px
import streamlit as st
import config
from services import insights_service as ins, campaign_service as camp, client_service as cs, publishing_service as pub
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
from utils.helpers import to_local, utcnow, fmt_dt

user = current_user()
ui.header("Analytics & Reports", "Real API numbers are kept separate from manual and demo numbers")
ui.show_flash()
clients = cs.list_clients(user)
if not clients:
    st.info("Add a client first."); st.stop()
today = to_local(utcnow()).date()
f = st.columns(5)
cid = f[0].selectbox("Client", [None] + [c.id for c in clients], format_func=lambda i: "All clients" if i is None else next(c.business_name for c in clients if c.id == i))
plat = f[1].selectbox("Platform", ["All"] + config.PLATFORMS)
camps = camp.list_campaigns(user, cid)
camp_id = f[2].selectbox("Campaign", [None] + [c["id"] for c in camps], format_func=lambda i: "All" if i is None else next(c["name"] for c in camps if c["id"] == i))
start = f[3].date_input("From", today - timedelta(days=90))
end = f[4].date_input("To", today)
src = st.multiselect("Data sources", ["api", "manual", "demo"], ["api", "manual", "demo"], help="api = fetched from the platform · manual = typed in · demo = sample data")

df = ins.report(user, cid, plat, camp_id, start, end)
if not df.empty:
    df = df[df["source"].isin(src)]
published = [p for p in pub.list_posts(user, cid, plat, "published", camp_id) if not p["demo"]]
if df.empty:
    st.info("No analytics yet. Publish posts, then use 'Add or fetch numbers' below, or load demo data in Settings.")
else:
    counts = df["source"].value_counts().to_dict()
    st.caption("Rows: " + " · ".join(f"{k}: {v}" for k, v in counts.items()) + (" ⚠️ includes DEMO data" if "demo" in counts else ""))
    k = st.columns(4)
    with k[0]: ui.kpi("Published posts", len(published))
    with k[1]: ui.kpi("Engagement", f"{int(df['engagement'].sum()):,}", "likes + comments + shares")
    with k[2]: ui.kpi("Reach", f"{int(df['reach'].sum()):,}")
    with k[3]: ui.kpi("Clicks", f"{int(df['clicks'].sum()):,}")
    k = st.columns(4)
    with k[0]: ui.kpi("Likes", f"{int(df['likes'].sum()):,}")
    with k[1]: ui.kpi("Comments", f"{int(df['comments'].sum()):,}")
    with k[2]: ui.kpi("Shares", f"{int(df['shares'].sum()):,}")
    with k[3]: ui.kpi("Impressions", f"{int(df['impressions'].sum()):,}", f"followers (latest max): {int(df['followers'].max()):,}")
    st.write("")
    c1, c2 = st.columns(2)
    by_plat = df.groupby("platform")[["likes", "comments", "shares", "reach", "impressions", "clicks", "engagement"]].sum().reset_index()
    c1.plotly_chart(px.bar(by_plat, x="platform", y="engagement", color="platform", title="Engagement by platform"), use_container_width=True)
    df["month"] = df["date"].dt.strftime("%Y-%m")
    monthly = df.groupby("month")[["engagement", "reach", "impressions", "clicks"]].sum().reset_index()
    c2.plotly_chart(px.line(monthly, x="month", y="engagement", markers=True, title="Engagement by month"), use_container_width=True)
    names = {c["id"]: c["name"] for c in camps}
    cdf = df[df["campaign_id"].notna()].assign(campaign=lambda d: d["campaign_id"].map(names))
    if not cdf.empty:
        st.plotly_chart(px.bar(cdf.groupby("campaign")["engagement"].sum().reset_index(), x="campaign", y="engagement", title="Campaign-wise engagement"), use_container_width=True)
    cl = {c.id: c.business_name for c in clients}
    by_client = df.assign(client=df["client_id"].map(cl)).groupby("client")[["engagement", "reach", "impressions", "clicks"]].sum().reset_index()
    st.subheader("Client-wise"); st.dataframe(by_client, use_container_width=True, hide_index=True)
    st.subheader("Month-by-month comparison")
    monthly["change vs previous %"] = (monthly["engagement"].pct_change() * 100).round(1)
    st.dataframe(monthly, use_container_width=True, hide_index=True)

    st.subheader("Export")
    e1, e2 = st.columns(2)
    e1.download_button("⬇️ CSV", df.drop(columns=["month"], errors="ignore").to_csv(index=False), "analytics.csv", "text/csv")
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4); st_ = getSampleStyleSheet()
        data = [list(by_plat.columns)] + by_plat.astype(str).values.tolist()
        t = Table(data); t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6d4aff")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), .3, colors.grey)]))
        doc.build([Paragraph(f"{config.APP_NAME}: Analytics report", st_["Title"]), Paragraph(f"{start} to {end} · sources: {', '.join(src)}", st_["Normal"]), Spacer(1, 12),
                   Paragraph(f"Published posts: {len(published)} · Engagement: {int(df['engagement'].sum()):,} · Reach: {int(df['reach'].sum()):,}", st_["Normal"]), Spacer(1, 12), t])
        e2.download_button("⬇️ PDF", buf.getvalue(), "analytics.pdf", "application/pdf")
    except ImportError:
        e2.caption("Install reportlab for PDF export.")

if can(user, "posts.publish") and published:
    st.subheader("Add or fetch numbers for a published post")
    pid = st.selectbox("Post", [p["id"] for p in published], format_func=lambda i: next(f"#{i} {p['platform']} · {fmt_dt(p['published_at'])} · {(p['caption'] or '')[:40]}" for p in published if p["id"] == i))
    if st.button("📡 Fetch likes/comments/shares from the platform (Facebook & Instagram)"):
        ok, msg = ins.fetch_from_platform(user, pid); ui.flash(msg, "success" if ok else "error"); st.rerun()
    with st.form("manual"):
        cols = st.columns(7)
        vals = {n: cols[i].number_input(n.title(), 0, step=1, key=f"m_{n}") for i, n in enumerate(ins.COLS)}
        if st.form_submit_button("Save manual numbers"):
            ok, msg = ins.add_manual(user, pid, vals); ui.flash(msg, "success" if ok else "error"); st.rerun()
