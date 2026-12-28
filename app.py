"""Savanna Fresh – the branch manager's spoilage dashboard."""
import math
from datetime import timedelta
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

import pipeline
import semantic_layer as sl
from forecast import forecast

st.set_page_config(page_title="Savanna Fresh", layout="wide", initial_sidebar_state="collapsed")

GREEN, RED, BLUE = "#2e8b62", "#c8322b", "#2a78d6"
GREY, INK = "#999", "#666"
SPLIT = {"Contribution": "#2e8b62", "Logistics": "#2a78d6", "Spoilage": "#f47230"}
PRODUCT_COLORS = ["#c8322b", "#f47230", "#e8b931", "#2e8b62", "#2a78d6", "#7c5cbf", "#999"]
SCREENS = ["Home", "Investigate", "Forecast"]
SPOILAGE_ALERT = 0.02
WARNING_ICON = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">'
                '<path fill="currentColor" d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/></svg>')
CAL_ICON = ('<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">'
            '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>'
            '<line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>')

CSS = """
<style>
header[data-testid="stHeader"] {display: none;}
[data-testid="stElementContainer"]:has(style) {display: none;}
[data-testid="stMarkdownContainer"]:has(> div, > ol) {margin-bottom: 0;}

/* page */
.stApp {background: #c5ccd6;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        color: #1a1a1a;}

/* container */
.stApp [data-testid="stMainBlockContainer"] {
    background: #f5f3ef;
    border-radius: 24px;
    padding: 0 36px 36px;
    max-width: 1180px;
    margin: 16px auto;
    box-shadow: 0 1px 12px rgba(0,0,0,.06);
}
.stApp [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {gap: 14px;}

/* nav */
[data-testid="stLayoutWrapper"]:has(> .st-key-appbar) {
    position: sticky; top: 0; z-index: 50;
    background: #f5f3ef;
    padding: 16px 0 4px;
}
.st-key-appbar {height: 40px; gap: 12px; flex-wrap: nowrap; background: transparent; padding: 0;}
.brand {font-weight: 700; font-size: .92rem; color: #1a1a1a; white-space: nowrap;}
.bar-meta {color: #8899a6; font-size: .72rem; text-align: right; white-space: nowrap;}
.st-key-appbar > :has(.bar-meta) {flex: 1 1 auto;}

/* pills */
.st-key-screen [data-testid="stButtonGroup"] > div {gap: 4px; background: transparent !important; padding: 0 !important; border: 0 !important;}
.st-key-screen button {border: 1px solid rgba(0,0,0,.08) !important; background: rgba(255,255,255,.5) !important;
                       border-radius: 20px !important; height: 30px; min-height: 30px; padding: 0 14px;
                       box-shadow: none !important;}
.st-key-screen button p {font-size: .78rem; font-weight: 500; color: #666;}
.st-key-screen button p::before {display: none !important;}
.st-key-screen button:hover {background: rgba(255,255,255,.8) !important;}
.st-key-screen button[aria-checked="true"] {background: #1e293b !important; border-color: #1e293b !important;}
.st-key-screen button[aria-checked="true"] p {color: #fff !important; font-weight: 600;}
.st-key-persona {order: 5;}
.st-key-persona [data-baseweb="select"] > div {border-radius: 20px; min-height: 30px; height: 30px;
              border-color: rgba(0,0,0,.08); background: rgba(255,255,255,.5);}

/* greeting */
.header-row {display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px 32px; margin-bottom: 4px;}
.greeting-title {font-size: 1.5rem; font-weight: 700; color: #1a1a1a;}
.greeting-sub {font-size: .82rem; color: #8899a6; margin-top: 2px;}
.header-stats {display: flex; gap: 28px;}
.header-stat {text-align: right;}
.header-stat-label {font-size: .7rem; color: #8899a6; font-weight: 500; letter-spacing: .02em;}
.header-stat-value {font-size: 1.3rem; font-weight: 700; margin-top: 2px; font-variant-numeric: tabular-nums;}
.header-stat-value.warn {color: #c8322b;}
.header-stat-value.ok {color: #2e8b62;}

/* cards */
[class*="st-key-card_"] {
    background: rgba(255,255,255,.5);
    border: 1px solid rgba(0,0,0,.05);
    border-radius: 16px;
    padding: 20px 24px;
}
.card-head {display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; flex-wrap: wrap; gap: 6px;}
.card-title {font-weight: 600; font-size: .95rem;}
.card-controls {display: flex; align-items: center; gap: 8px;}
.chip {display: inline-flex; align-items: center; gap: 5px;
       background: rgba(0,0,0,.03); border: 1px solid rgba(0,0,0,.06);
       border-radius: 8px; padding: 4px 10px; font-size: .72rem; color: #666;}
.dots {color: #bbb; font-size: 1.2rem; cursor: default; padding: 0 2px;}
.card-sub {font-size: .78rem; color: #8899a6; margin-top: 2px;}

/* donut */
.donut-item {display: flex; align-items: center; gap: 8px; padding: 7px 0; font-size: .82rem;
             border-top: 1px dashed rgba(0,0,0,.08);}
.donut-item:first-child {border-top: 0; padding-top: 0;}
.donut-dot {width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0;}
.donut-name {flex: 1; color: #666;}
.donut-val {font-weight: 600; font-variant-numeric: tabular-nums; color: #1a1a1a;}

/* kpi */
.kpi {padding: 12px 0; border-bottom: 1px solid rgba(0,0,0,.05);}
.kpi:last-child {border-bottom: 0;}
.kpi-label {font-size: .75rem; color: #8899a6;}
.kpi-value {font-size: 1.3rem; font-weight: 700; margin-top: 2px; font-variant-numeric: tabular-nums;}
.stat-row {display: flex; gap: 32px; padding: 10px 0;}
.stat-item .stat-num {font-size: 1.5rem; font-weight: 700; font-variant-numeric: tabular-nums;}
.stat-item .stat-label {font-size: .75rem; color: #8899a6; margin-top: 2px;}
.delta {font-size: .78rem; font-weight: 500; margin-top: 3px; display: inline-flex; align-items: center; gap: 3px;}
.delta.bad {color: #c8322b;}
.delta.good {color: #2e8b62;}
.label {font-size: .78rem; color: #8899a6;}
.cause {font-size: .92rem; line-height: 1.55; margin-top: 4px;}

/* legend */
.legend {display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: .78rem; color: #8899a6;}
.legend b {font-weight: 600; color: #1a1a1a;}
.legend i {display: inline-block; width: 8px; height: 8px; margin-right: 5px; border-radius: 2px;}
.legend i.line {width: 14px; height: 2px; vertical-align: middle; border-radius: 0;}
.legend i.band {opacity: .35;}

/* actions */
.todo {list-style: none; margin: 0 !important; padding: 0 !important;}
.todo li {padding: 10px 0 !important; margin: 0 !important; border-top: 1px solid rgba(0,0,0,.05);}
.todo li:first-child {border-top: 0; padding-top: 0 !important;}
.todo b {display: block; font-weight: 600; font-size: .86rem;}
.todo span {display: block; color: #8899a6; font-size: .8rem; line-height: 1.4; margin-top: 2px;}

/* grids */
.rows {display: grid; grid-template-columns: 1fr auto auto; column-gap: 16px; font-size: .85rem;}
.st-key-card_cold .rows {max-height: 230px; overflow-y: auto; align-content: start;}
.rows > span {padding: 7px 0; border-top: 1px solid rgba(0,0,0,.05);}
.rows > span:nth-child(-n+3) {border-top: 0; padding-top: 0;}
.rows .num {text-align: right; font-weight: 600; font-variant-numeric: tabular-nums;}
.rows .state {font-size: .82rem; color: #8899a6;}
.rows .state i {display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: #2e8b62; margin-right: 5px;}
.rows .state.warm {color: #c8322b; font-weight: 600;}
.rows .state.warm i {background: #c8322b;}
.calc {display: grid; grid-template-columns: 1fr auto; font-size: .85rem;}
.calc > span {padding: 7px 0; border-top: 1px solid rgba(0,0,0,.05);}
.calc > span:nth-child(-n+2) {border-top: 0;}
.calc .num {text-align: right; font-weight: 600; font-variant-numeric: tabular-nums;}
.calc .total {font-weight: 700; border-top: 2px solid #1a1a1a;}
.pair {display: grid; grid-template-columns: 1fr 1fr;}
.pair > div + div {border-left: 1px solid rgba(0,0,0,.05); padding-left: 20px;}
.pair .value {font-size: 1.15rem; font-weight: 600; margin-top: 2px;}
.pair .delta {font-size: .78rem; margin-top: 4px;}

/* widgets */
.stApp [data-baseweb="select"] > div {background: rgba(255,255,255,.65); border: 1px solid rgba(0,0,0,.08); border-radius: 10px; color: #1a1a1a;}
.stApp [data-baseweb="popover"] {border-radius: 10px;}
.stApp label {color: #1a1a1a;}
.stApp [data-testid="stMarkdownContainer"] p {color: #1a1a1a;}
.stApp .stCaption {color: #8899a6 !important;}
.stApp [data-testid="stTextInput"] input, .stApp textarea {background: rgba(255,255,255,.65); border-color: rgba(0,0,0,.08); border-radius: 10px; color: #1a1a1a;}
.stApp [data-testid="stFormSubmitButton"] button {background: #1e293b; color: #fff; border: 0; border-radius: 10px;}
.stApp [data-testid="stFormSubmitButton"] button:hover {background: #334155;}
.stApp [data-testid="stExpander"] {border-color: rgba(0,0,0,.06); border-radius: 12px;}
.stApp [data-testid="stRadio"] label span {color: #1a1a1a !important;}
.stApp [data-testid="stForm"] {border-color: rgba(0,0,0,.06); border-radius: 12px;}

/* days toggle */
.st-key-days [data-testid="stButtonGroup"] > div {background: rgba(0,0,0,.03); border-radius: 10px; padding: 2px; border: 1px solid rgba(0,0,0,.06);}
.st-key-days button {border-radius: 8px !important; border: 0 !important; font-weight: 500 !important; color: #8899a6 !important;}
.st-key-days button[aria-checked="true"] {background: rgba(255,255,255,.8) !important; color: #1a1a1a !important;
                                          box-shadow: 0 1px 2px rgba(0,0,0,.06) !important;}

/* alarm */
[class*="st-key-alert"] {background: #c8322b; border-radius: 12px; padding: 12px 16px; gap: 10px 16px;}
[class*="st-key-alert"] > :first-child {flex: 1 1 260px;}
[class*="st-key-alert"] p, [class*="st-key-alert"] div {color: #fff;}
.alarm-title {display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: .86rem;}
.alarm-sub {font-size: .8rem; opacity: .85; margin: 2px 0 0 26px;}
[class*="st-key-alert"] [data-testid="stBaseButton-primary"] {background: rgba(0,0,0,.2); border: 0; border-radius: 10px;}
[class*="st-key-alert"] [data-testid="stBaseButton-primary"] p {color: #fff; font-weight: 600;}
[class*="st-key-alert"] [data-testid="stPopover"] button {background: rgba(0,0,0,.15);
                         border: 1px solid rgba(255,255,255,.25); border-radius: 10px;}
[class*="st-key-alert"] [data-testid="stPopover"] button p {color: #fff;}

.foot {font-size: .72rem; color: #9aa; text-align: center; margin-top: 24px;}

/* phone */
@media (max-width: 640px) {
  .stApp [data-testid="stMainBlockContainer"] {border-radius: 20px; padding: 0 16px 80px; margin: 8px;}
  .st-key-appbar {height: auto; padding: 4px 0; flex-wrap: wrap;}
  .st-key-screen {position: fixed; left: 8px; right: 8px; bottom: 8px; z-index: 100;
                  width: auto !important; max-width: none !important;
                  background: rgba(255,255,255,.95); border-radius: 16px;
                  box-shadow: 0 2px 12px rgba(0,0,0,.12);
                  padding: 6px 12px env(safe-area-inset-bottom);}
  .st-key-screen [data-testid="stButtonGroup"] > div {width: 100%; display: flex;}
  .st-key-screen button {flex: 1; height: 38px; min-height: 38px; padding: 0 8px;}
  .st-key-screen button p {font-size: .76rem;}
  .bar-meta {display: none;}
  .header-stats {flex-wrap: wrap; gap: 12px 20px;}
  .header-stat {text-align: left;}
  .greeting-title {font-size: 1.3rem;}
  [class*="st-key-card_"] {border-radius: 12px; padding: 16px;}
}
</style>
"""


@st.cache_resource(show_spinner="Building the warehouse (first run only)...")
def build_warehouse():
    if not sl.DB.exists():
        pipeline.build(verbose=False)

query = st.cache_data(sl.query)
data_dates = st.cache_data(sl.data_dates)


@st.cache_data
def sales_forecast(persona, branch, product, start, end):
    sales = sl.query("units_sold", persona, start, end, ("date",), branch, product)
    sales = sales.set_index(pd.to_datetime(sales["date"]))["units_sold"]
    return (sales, *forecast(sales))


kes = lambda amt: f"KES {amt:,.0f}"


def periods(days):
    recent = (LAST_DAY - timedelta(days=days - 1), LAST_DAY)
    earlier = (LAST_DAY - timedelta(days=2 * days - 1), LAST_DAY - timedelta(days=days))
    return recent, earlier


def signed(pts):
    pts = round(pts, 1)
    return "0.0" if pts == 0 else f"{pts:+.1f}"


def html(markup, **kw):
    st.markdown(markup, unsafe_allow_html=True, **kw)


def delta(text, up, up_is_good):
    cls = "good" if up == up_is_good else "bad"
    return f'<div class="delta {cls}">{"▲" if up else "▼"} {text}</div>'


def chip_header(title, period="This week"):
    chip = f'<span class="chip">{CAL_ICON} {period}</span>' if period else ""
    html(f'<div class="card-head"><span class="card-title">{title}</span>'
         f'<div class="card-controls">{chip}'
         f'<span class="dots">&#x22EE;</span></div></div>')


def card_header(title, subtitle="", right=""):
    sub = f'<div class="card-sub">{subtitle}</div>' if subtitle else ""
    html(f'<div class="card-head"><div><span class="card-title">{title}</span>{sub}</div>{right}</div>')


def legend(items):
    return '<div class="legend">' + "".join(
        f'<span><i class="{key}" style="background:{c}"></i>{lbl}</span>' for lbl, c, key in items
    ) + "</div>"


def style(chart):
    return chart.configure_view(strokeWidth=0).configure(background="transparent").configure_axis(
        labelColor="#8899a6", titleColor="#666", gridColor="#f0f0f0", domainColor="#e0e0e0", tickColor="#e0e0e0",
        labelFontSize=11, titleFontSize=11, titleFontWeight="normal"
    ).properties(padding={"left": 5, "right": 36, "top": 5, "bottom": 5})


def hover(data, x, y, tooltip):
    sel = alt.selection_point(nearest=True, on="pointerover", fields=["date"], empty=False)
    base = alt.Chart(data).encode(x=x, y=y)
    catcher = base.mark_point(opacity=0, size=400).encode(tooltip=tooltip).add_params(sel)
    rule = alt.Chart(data).mark_rule(color="#e0e0e0").encode(x=x).transform_filter(sel)
    dot = base.mark_point(filled=True, size=70, color="#1a1a1a", stroke="#ffffff",
                          strokeWidth=2, opacity=1).transform_filter(sel)
    label = base.mark_text(align="left", dx=8, dy=-16, color="#1a1a1a", limit=120,
                           fontWeight="bold", stroke="#ffffff", strokeWidth=3
                           ).encode(text="label:N").transform_filter(sel)
    return catcher + rule + dot + label


def open_screen(name):
    st.session_state.screen = name


def visible_decisions(own_branch):
    return [d for d in st.session_state.log if own_branch is None or d["Branch"] == own_branch]


def alert_box(key, title, detail, *, show_button=False, sms=None):
    with st.container(key=key, horizontal=True, vertical_alignment="center"):
        html(f'<div class="alarm-title">{WARNING_ICON}{title}</div><div class="alarm-sub">{detail}</div>')
        if sms:
            with st.popover("SMS preview", icon=":material/sms:"):
                st.markdown(sms)
                st.caption("Preview only. Nothing is sent from this demo.")
        if show_button:
            st.button("Investigate", type="primary", icon=":material/arrow_forward:", icon_position="right",
                      on_click=open_screen, args=("Investigate",))


def product_donut(products):
    sorted_p = products.sort_values("spoilage_cost", ascending=False)
    top = sorted_p.head(5).copy()
    rest_sum = sorted_p.iloc[5:].spoilage_cost.sum() if len(sorted_p) > 5 else 0
    if rest_sum > 0:
        top = pd.concat([top, pd.DataFrame([{"product": "Other", "spoilage_cost": rest_sum}])])
    colors = PRODUCT_COLORS[:len(top)]
    total = top.spoilage_cost.sum() or 1
    donut = alt.Chart(top).mark_arc(innerRadius=50, outerRadius=80, padAngle=0.02, cornerRadius=3).encode(
        theta=alt.Theta("spoilage_cost:Q", stack=True),
        color=alt.Color("product:N", scale=alt.Scale(domain=top["product"].tolist(), range=colors), legend=None),
        tooltip=[alt.Tooltip("product:N", title=""), alt.Tooltip("spoilage_cost:Q", format=",.0f", title="KES")]
    )
    center = alt.Chart(pd.DataFrame([{"t": kes(int(total))}])).mark_text(
        fontSize=16, fontWeight="bold", color="#1a1a1a"
    ).encode(text="t:N")
    sub = alt.Chart(pd.DataFrame([{"t": "Total spoilage"}])).mark_text(
        fontSize=10, color="#8899a6", dy=18
    ).encode(text="t:N")
    chart = style((donut + center + sub).properties(height=210, width=210))
    items = list(zip(top["product"], top["spoilage_cost"], colors))
    return chart, items


def comparison_bars(data, rate_col, name_col, avg_rate):
    data = data.copy()
    data["pct"] = (data[rate_col].astype(float) * 100).round(1)
    data["status"] = data[rate_col].astype(float).apply(lambda r: "Above avg" if r > avg_rate else "Below avg")
    order = data.sort_values("pct", ascending=False)[name_col].tolist()
    bars = alt.Chart(data).mark_bar(cornerRadiusEnd=4, size=18).encode(
        x=alt.X("pct:Q", title=None, axis=alt.Axis(tickCount=4, labelExpr="datum.value + '%'")),
        y=alt.Y(f"{name_col}:N", sort=order, title=None, axis=alt.Axis(labelLimit=100)),
        color=alt.Color("status:N", scale=alt.Scale(domain=["Above avg", "Below avg"], range=[RED, GREEN]), legend=None),
    )
    labels = alt.Chart(data).mark_text(align="left", dx=4, fontSize=11, fontWeight="bold", color="#1a1a1a",
                                       stroke="#ffffff", strokeWidth=3).encode(
        x="pct:Q", y=alt.Y(f"{name_col}:N", sort=order), text=alt.Text("pct:Q", format=".1f")
    )
    avg_df = pd.DataFrame([{"avg": avg_rate * 100, "tip": f"Avg {avg_rate:.1%}"}])
    avg_line = alt.Chart(avg_df).mark_rule(color=INK, strokeDash=[3, 3]).encode(
        x="avg:Q", tooltip=alt.Tooltip("tip:N", title=""))
    return style(avg_line + bars + labels).properties(height=max(len(data) * 32 + 20, 160))


def trend_chart(trend, recent_days, accent):
    df = trend.assign(date=pd.to_datetime(trend["date"]),
                      rate=trend["spoilage_rate"].astype(float) * 100)
    df["label"] = df.rate.map(lambda r: f"{r:.1f}%")
    cut = df.date.iloc[-recent_days]
    x = alt.X("date:T", title=None, axis=alt.Axis(format="%d %b", tickCount=4, grid=False))
    y = alt.Y("rate:Q", title=None, scale=alt.Scale(zero=False),
              axis=alt.Axis(tickCount=3, labelExpr="datum.value + '%'"))
    older = alt.Chart(df[df.date <= cut]).mark_line(color="#ddd", strokeWidth=1.5).encode(x=x, y=y)
    recent = alt.Chart(df[df.date >= cut]).mark_area(
        line={"color": accent, "strokeWidth": 2.5},
        color=accent, opacity=0.2
    ).encode(x=x, y=y)
    dot = alt.Chart(df.tail(1)).mark_point(filled=True, size=50, color=accent, stroke="#ffffff",
                                           strokeWidth=2, opacity=1).encode(x=x, y=y)
    tip = [alt.Tooltip("date:T", title="Day", format="%a %d %b"), alt.Tooltip("label:N", title="Spoilage")]
    return style(older + recent + dot + hover(df, x, y, tip)).properties(height=220)


def waterfall(effect, rate_before, rate_now):
    levels = (rate_before * 100 + effect.cumsum()).tolist() + [rate_before * 100]
    floor = max(0, math.floor(min(levels)) - 1)
    rows = [("Before", floor, rate_before * 100, "Total", f"{rate_before:.1%}", f"{rate_before:.1%}")]
    running = rate_before * 100
    biggest = set(effect.abs().nlargest(3).index)
    for item, points in effect.items():
        kind = "Pushed it up" if points > 0 else "Pulled it down"
        rows.append((item, running, running + points, kind, signed(points) if item in biggest else "", signed(points)))
        running += points
    rows.append(("Now", floor, rate_now * 100, "Total", f"{rate_now:.1%}", f"{rate_now:.1%}"))
    steps = pd.DataFrame(rows, columns=["step", "start", "end", "kind", "label", "tip"])
    steps["label_at"] = steps[["start", "end"]].max(axis=1)
    base = alt.Chart(steps).encode(y=alt.Y("step:N", sort=None, title=None))
    bars = base.mark_bar(size=14).encode(
        x=alt.X("start:Q", title="Spoilage rate (% of stock received, at cost)", scale=alt.Scale(zero=False),
                axis=alt.Axis(tickCount=6)),
        x2="end:Q",
        color=alt.Color("kind:N", legend=None,
                        scale=alt.Scale(domain=["Pushed it up", "Pulled it down", "Total"], range=[RED, BLUE, GREY])),
        tooltip=[alt.Tooltip("step:N", title="Item"), alt.Tooltip("tip:N", title="Points")],
    )
    labels = base.mark_text(align="left", dx=4, color="#1a1a1a", fontSize=11).encode(x="label_at:Q", text="label:N")
    return style(bars + labels).properties(height=24 * len(steps) + 40)


def show_home(persona, own_branch):
    this_week, last_week = periods(7)
    rate = query("spoilage_rate", persona, *this_week).iloc[0, 0]
    rate_before = query("spoilage_rate", persona, *last_week).iloc[0, 0]
    names = ("gross_profit_sales", "allocated_logistics", "allocated_spoilage", "contribution")
    profit = query(names, persona, *this_week).iloc[0]
    profit_before = query(names, persona, *last_week).iloc[0]
    trend = query("spoilage_rate", persona, LAST_DAY - timedelta(days=27), LAST_DAY, ("date",))
    rooms = sl.cold_rooms(persona)
    warm = rooms[rooms.temp_c > sl.COLD_ROOM_MAX_C]
    points = (rate - rate_before) * 100
    gp_change = (profit.gross_profit_sales / profit_before.gross_profit_sales - 1) * 100

    app_url = (st.context.url or "http://localhost:8501/").split("?")[0]
    for i, room in enumerate(warm.itertuples()):
        sms = (f"Savanna Fresh: {room.branch_name} cold room is at {room.temp_c}C, above {sl.COLD_ROOM_MAX_C}C "
               f"for {room.minutes_above} min. Move stock to a working unit and call the technician. "
               f"Details: {app_url}?screen=Investigate")
        alert_box(f"alert_room_{i}", f"{room.branch_name} cold room is at {room.temp_c} °C",
                  f"Above {sl.COLD_ROOM_MAX_C} °C for {room.minutes_above} minutes, last reading {room.latest:%H:%M}",
                  show_button=i == 0, sms=sms)
    if warm.empty and points >= SPOILAGE_ALERT * 100:
        alert_box("alert_spoilage", f"Spoilage is up {points:.1f} points on last week",
                  "See which product is behind it before placing today's order.", show_button=True)

    cold_text = f"{rooms.iloc[0].temp_c} °C" if not rooms.empty else "N/A"
    cold_cls = "warn" if not warm.empty else "ok"
    cold_label = "Cold Room" if own_branch or rooms.empty else f"Warmest cold room: {escape(rooms.iloc[0].branch_name)}"
    overview = escape(own_branch) if own_branch else f"{len(rooms)} branches"
    html(f'''<div class="header-row">
        <div>
            <div class="greeting-title">Good morning</div>
            <div class="greeting-sub">{overview} overview</div>
        </div>
        <div class="header-stats">
            <div class="header-stat">
                <div class="header-stat-label">Spoilage Rate (7d)</div>
                <div class="header-stat-value">{rate:.1%}</div>
                {delta(f"{abs(points):.1f} pts vs last week", points > 0, up_is_good=False)}
            </div>
            <div class="header-stat">
                <div class="header-stat-label">Gross Profit (7d)</div>
                <div class="header-stat-value">{kes(profit.gross_profit_sales)}</div>
                {delta(f"{abs(gp_change):.1f}% vs last week", gp_change > 0, up_is_good=True)}
            </div>
            <div class="header-stat">
                <div class="header-stat-label">{cold_label}</div>
                <div class="header-stat-value {cold_cls}">{cold_text}</div>
            </div>
        </div>
    </div>''')

    spoiled = query("spoilage_cost", persona, *this_week, ("product",))
    donut_col, bars_col = st.columns(2, gap="medium")

    with donut_col:
        with st.container(key="card_product"):
            chip_header("Spoilage by Product")
            chart, items = product_donut(spoiled)
            dcol, lcol = st.columns([1.2, 1], gap="small")
            with dcol:
                st.altair_chart(chart, width="stretch")
            with lcol:
                legend_html = "".join(
                    f'<div class="donut-item"><span class="donut-dot" style="background:{c}"></span>'
                    f'<span class="donut-name">{escape(str(n))}</span>'
                    f'<span class="donut-val">{kes(v)}</span></div>'
                    for n, v, c in items
                )
                html(f'<div style="padding-top:16px">{legend_html}</div>')

    with bars_col:
        with st.container(key="card_comparison"):
            color_key = legend([("Above avg", RED, "box"), ("Below avg", GREEN, "box")])
            if own_branch is None:
                card_header("Branch Spoilage Rate (%)", f"This week, company avg {rate:.1%}", color_key)
                raw = query(("spoilage_cost", "received_cost"), persona, *this_week, ("branch",))
                raw["rate"] = raw.spoilage_cost.astype(float) / raw.received_cost.astype(float).replace(0, 1)
                st.altair_chart(comparison_bars(raw, "rate", "branch", rate), width="stretch")
            else:
                card_header("Product Spoilage Rate (%)", f"This week, branch avg {rate:.1%}", color_key)
                raw = query(("spoilage_cost", "received_cost"), persona, *this_week, ("product",), own_branch)
                raw["rate"] = raw.spoilage_cost.astype(float) / raw.received_cost.astype(float).replace(0, 1)
                st.altair_chart(comparison_bars(raw, "rate", "product", rate), width="stretch")

    trend_col, side_col = st.columns([3, 2], gap="medium")

    with trend_col:
        with st.container(key="card_trend"):
            chip_header("Spoilage Trend", "4 weeks")
            html(f'<div style="display:flex;gap:24px;margin-bottom:4px">'
                 f'<div><div class="kpi-label">Last 7 days</div>'
                 f'<div style="font-size:1.1rem;font-weight:700">{rate:.1%}</div></div>'
                 f'<div><div class="kpi-label">Change</div>'
                 f'{delta(f"{abs(points):.1f} pts vs last week", points > 0, up_is_good=False)}</div></div>')
            st.altair_chart(trend_chart(trend, 7, RED if points > 0 else GREEN), width="stretch")

    with side_col:
        with st.container(key="card_cold"):
            chip_header("Cold Rooms", "Live")
            cells = ""
            for room in rooms.itertuples():
                too_warm = room.temp_c > sl.COLD_ROOM_MAX_C
                state = "Too warm" if too_warm else "OK"
                cells += (f"<span>{room.branch_name}</span><span class='num'>{room.temp_c} °C</span>"
                          f"<span class='state{' warm' if too_warm else ''}'><i></i>{state}</span>")
            html(f'<div class="rows">{cells}</div>')

        with st.container(key="card_actions"):
            chip_header("Today", None)
            worst = spoiled.sort_values("spoilage_cost", ascending=False).iloc[0]
            actions = []
            for room in warm.itertuples():
                actions.append(("Call the cold-room technician", f"{room.branch_name}"))
                actions.append(("Move or check stock in the cold room",
                                f"{room.branch_name}, stock may spoil while waiting for the technician"))
            actions.append((f"Sell or discount ripe {escape(worst['product'])} first",
                            f"{kes(worst['spoilage_cost'])} spoiled in 7 days"))
            actions.append(("Check forecast", "Today's suggested order"))
            html('<ol class="todo">' + "".join(f"<li><b>{t}</b><span>{d}</span></li>" for t, d in actions) + "</ol>")


def show_investigate(persona, own_branch):
    with st.container(key="card_analysis"):
        html('<div class="card-title">What moved spoilage</div>')
        c1, c2, _ = st.columns([1, 1.5, 1.5])
        with c1:
            days = st.segmented_control("Compare", [7, 14, 28], default=7, required=True, key="days",
                                        format_func=lambda d: f"{d}d", width="stretch", label_visibility="collapsed")
        branch = own_branch
        with c2:
            if own_branch is None:
                this_week, _ = periods(7)
                branches = query("units_sold", persona, *this_week, ("branch",))["branch"].tolist()
                choice = st.selectbox("Branch", ["All branches", *branches], label_visibility="collapsed")
                branch = None if choice == "All branches" else choice

        recent, earlier = periods(days)
        dim = "product" if branch else "branch"
        names_q = ("spoilage_cost", "received_cost")
        now = query(names_q, persona, *recent, (dim,), branch).set_index(dim).astype(float)
        before = query(names_q, persona, *earlier, (dim,), branch).set_index(dim).astype(float)
        now, before = now.align(before, join="outer", fill_value=0)
        rate_now = now.spoilage_cost.sum() / now.received_cost.sum()
        rate_before = before.spoilage_cost.sum() / before.received_cost.sum()

        def above_old_rate(df):
            return (df.spoilage_cost - rate_before * df.received_cost) / df.received_cost.sum()

        effect = ((above_old_rate(now) - above_old_rate(before)) * 100).sort_values(ascending=False)
        top, biggest = effect.index[0], effect.iloc[0]
        top_now = now.spoilage_cost[top] / now.received_cost[top]
        top_before = before.spoilage_cost[top] / before.received_cost[top]

        if biggest <= 0:
            why = "No single item pushed spoilage up in this period."
        else:
            why = (f"<b>{escape(top)}</b> pushed it up the most, by {biggest:.1f} points. "
                   f"Its own spoilage rate went from {top_before:.1%} to {top_now:.1%}.")
            if branch is None and biggest > (rate_now - rate_before) * 100:
                why += " Better results in other branches hide this in the company average."
        suspect = branch or top
        rooms = sl.cold_rooms(persona)
        if suspect in set(rooms[rooms.temp_c > sl.COLD_ROOM_MAX_C].branch_name):
            why += (f" The {suspect} cold room is also above {sl.COLD_ROOM_MAX_C} °C this morning, so check it first. "
                    "This is a likely cause, not proof.")

        pts = (rate_now - rate_before) * 100

        html(f'<div class="card-sub">{branch or "All branches"}, last {days} days against the {days} before</div>')
        html(f'<div class="stat-row">'
             f'<div class="stat-item"><div class="stat-label">Rate now</div><div class="stat-num">{rate_now:.1%}</div></div>'
             f'<div class="stat-item"><div class="stat-label">Rate before</div><div class="stat-num">{rate_before:.1%}</div></div>'
             f'<div class="stat-item"><div class="stat-label">Change</div>'
             + delta(f"{abs(pts):.1f} pts", pts > 0, up_is_good=False) + '</div></div>')

        html(f'<div class="cause">{why}</div>')

        card_header("What moved it", f"Points each {dim} added to the rate or took off it",
                    legend([("Pushed it up", RED, "box"), ("Pulled it down", BLUE, "box"), ("Total", GREY, "box")]))
        st.altair_chart(waterfall(effect, rate_before, rate_now), width="stretch")
        with st.expander("See the breakdown as a table"):
            st.dataframe(effect.round(2).rename("Points").rename_axis(dim.title()).reset_index(),
                         hide_index=True, width="stretch")
        if st.toggle("Show the SQL behind these numbers"):
            sql, params = sl.compile_sql(names_q, persona, *recent, (dim,), branch)
            st.code(sl.sql_for_display(sql, params), language="sql")
            st.caption("The formulas come from semantic/metrics.yml and the branch filter is added by the "
                       "semantic layer. This screen writes neither.")

    with st.container(key="card_decide"):
        html(f'<div class="card-title">Decide</div>')
        html(f'<div class="label">Recorded against {suspect}. Branch managers only see their own branch.</div>')
        mark_down = f"Mark down {top} today" if branch else "Mark down at-risk stock today"
        form_side, log_side = st.columns([1, 1.3], gap="large")
        with form_side, st.form("decide"):
            action = st.radio("Action", ["Move stock to a working cold room and call the technician", mark_down,
                                         "Cut today's order", "No action, keep watching"],
                              label_visibility="collapsed")
            reason = st.text_input("Reason (optional)")
            if st.form_submit_button("Record decision", type="primary"):
                st.session_state.log.append({
                    "Time": pd.Timestamp.now("Africa/Nairobi").strftime("%d %b %H:%M"),
                    "Role": persona, "Branch": suspect, "Decision": action, "Reason": reason,
                })
                st.success("Decision recorded.")
        with log_side:
            decisions = visible_decisions(own_branch)
            if decisions:
                st.dataframe(pd.DataFrame(decisions), hide_index=True, width="stretch")
            else:
                html('<div class="label">No decisions recorded yet.</div>')


def show_forecast(persona, own_branch):
    this_week, _ = periods(7)
    branch = own_branch
    chart_col, order_col = st.columns([2, 1], gap="medium")

    with chart_col:
        with st.container(key="card_fchart"):
            html(f'<div class="card-title">Today\'s order</div>')
            c1, c2 = st.columns(2)
            with c1:
                if own_branch is None:
                    branches = query("units_sold", persona, *this_week, ("branch",))["branch"].tolist()
                    warmest = sl.cold_rooms(persona).branch_name.iloc[0]
                    branch = st.selectbox("Branch", branches, index=branches.index(warmest),
                                          label_visibility="collapsed")
            products = query("received_cost", persona, *this_week, ("product", "unit"))
            product_names = products["product"].tolist()
            default_product = product_names.index("Tomatoes") if "Tomatoes" in product_names else 0
            with c2:
                product = st.selectbox("Product", product_names, index=default_product,
                                       label_visibility="collapsed")

            unit = products.set_index("product").at[product, "unit"]
            unit = "litres" if unit == "litre" else unit
            history, table, model_miss, naive_miss = sales_forecast(persona, branch, product, FIRST_DAY, LAST_DAY)
            day = table.iloc[0]
            busy_day = round(day.high)
            left_over = sl.closing_stock(persona, branch, product)
            order = max(0, busy_day - left_over)

            html(f'<div class="card-sub">{branch}, {escape(product)}, forecast for the next 14 days</div>')
            card_header("Daily sales", f"Last six weeks and the next 14 days, in {unit}",
                        legend([("Actual sales", GREY, "line"), ("Forecast", BLUE, "line"),
                                ("Likely range", BLUE, "band")]))
            actual = history.tail(42).rename("units").rename_axis("date").reset_index().assign(series="Actual sales")
            predicted = table.rename(columns={"forecast": "units"}).assign(series="Forecast")
            both = pd.concat([actual, predicted])
            both["label"] = both.units.map(lambda u: f"{u:.0f} {unit}")
            x = alt.X("date:T", title=None, axis=alt.Axis(format="%d %b", tickCount=6, grid=False))
            y = alt.Y("units:Q", title=None, axis=alt.Axis(tickCount=4))
            band = alt.Chart(predicted).mark_area(color=BLUE, opacity=0.08).encode(x=x, y="low:Q", y2="high:Q")
            lines = alt.Chart(both).mark_line(strokeWidth=1.5).encode(
                x=x, y=y, color=alt.Color("series:N", legend=None,
                                          scale=alt.Scale(domain=["Actual sales", "Forecast"], range=[GREY, BLUE])))
            tip = [alt.Tooltip("date:T", title="Day", format="%a %d %b"), alt.Tooltip("label:N", title="Units"),
                   alt.Tooltip("series:N", title="Series")]
            st.altair_chart(style(band + lines + hover(both, x, y, tip)).properties(height=260), width="stretch")
            html('<div class="label">The shaded range held about 8 out of 10 past days in testing. '
                 'The order covers the top of it.</div>')
            with st.expander("See the 14 days as a table"):
                days_tbl = table.assign(date=table.date.dt.strftime("%a %d %b")).round(0)
                st.dataframe(days_tbl.rename(columns={"date": "Day", "forecast": "Expected", "low": "Low", "high": "High"}),
                             hide_index=True, width="stretch")
            html('<div class="label">The forecast doesn\'t know about Christmas and New Year demand, '
                 'promotions or weather, so adjust the order for those.</div>')

    with order_col:
        with st.container(key="card_order"):
            html(f'<div class="card-title">Order</div>')
            html(f'<div class="kpi"><div class="kpi-value" style="font-size:1.6rem">{order} {unit}</div>'
                 f'<div class="kpi-label">for {day.date:%a} {day.date.day} {day.date:%b}</div></div>')
            html(f'<div class="calc"><span>Expected sales</span><span class="num">{day.forecast:.0f} {unit}</span>'
                 f'<span>Busy day, top of range</span><span class="num">{busy_day} {unit}</span>'
                 f'<span>Left from yesterday</span><span class="num">− {left_over} {unit}</span>'
                 f'<span class="total">Order</span><span class="num total">{order} {unit}</span></div>')
            if order == 0:
                html('<div class="label">Yesterday\'s stock already covers a busy day.</div>')
        with st.container(key="card_accuracy"):
            html(f'<div class="card-title">How far off is it?</div>')
            html(f'<div class="label">Share of units sold the forecast missed, tested on 6 past fortnights</div>')
            html(f'<div class="pair"><div><div class="label">This forecast</div>'
                 f'<div class="value">{model_miss:.0%}</div></div>'
                 f'<div><div class="label">Repeat last week</div><div class="value">{naive_miss:.0%}</div></div></div>')


build_warehouse()
FIRST_DAY, LAST_DAY, AS_OF = data_dates()

personas = list(sl.PERSONAS)
default_p = personas[1]
p = st.session_state.get("persona", default_p)
if p not in sl.PERSONAS:
    p = default_p
own = sl.PERSONAS[p]

this_wk = (LAST_DAY - timedelta(days=6), LAST_DAY)
last_wk = (LAST_DAY - timedelta(days=13), LAST_DAY - timedelta(days=7))

html(CSS)
st.session_state.setdefault("log", [])

with st.container(key="appbar", horizontal=True, vertical_alignment="center"):
    html('<div class="brand">Savanna Fresh</div>')
    screen = st.segmented_control("Screen", SCREENS, default="Home", required=True, key="screen",
                                  bind="query-params", width="content", label_visibility="collapsed")
    persona = st.selectbox("Signed in as", personas, index=personas.index(p), key="persona", width=220,
                           format_func=lambda pp: pp.replace(" branch", ""), label_visibility="collapsed")
    own_branch = sl.PERSONAS[persona]
    html(f'<div class="bar-meta">{AS_OF:%d %b, %H:%M}</div>')

if screen == "Home":
    show_home(persona, own_branch)
elif screen == "Investigate":
    show_investigate(persona, own_branch)
else:
    show_forecast(persona, own_branch)

foot = "Synthetic data" if own_branch else "Synthetic data, 10 of 50 branches"
html(f'<div class="foot">{foot}</div>')
