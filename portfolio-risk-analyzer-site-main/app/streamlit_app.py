# UI and India-specific features adapted from portfolio-risk-analyzer-site
# Copyright (c) 2025 Nirmit Patel, MIT License (see LICENSE)
import numpy as np, pandas as pd, streamlit as st, yfinance as yf
import plotly.express as px, plotly.graph_objects as go
import account

st.set_page_config(page_title="RiskLens India", page_icon="📊", layout="wide")
SECTORS = {"RELIANCE":"Energy","ONGC":"Energy","TCS":"IT","INFY":"IT","WIPRO":"IT","HCLTECH":"IT",
 "HDFCBANK":"Financials","ICICIBANK":"Financials","SBIN":"Financials","AXISBANK":"Financials",
 "KOTAKBANK":"Financials","BAJFINANCE":"Financials","ITC":"Consumer","HINDUNILVR":"Consumer",
 "NESTLEIND":"Consumer","MARUTI":"Auto","M&M":"Auto","SUNPHARMA":"Pharma","CIPLA":"Pharma",
 "DRREDDY":"Pharma","BHARTIARTL":"Telecom","LT":"Industrials","TATASTEEL":"Metals","NTPC":"Utilities"}
CRASHES = {"2008 Financial Crisis":("2008-01-01","2009-03-31"),
 "2020 COVID Crash":("2020-01-15","2020-04-15"), "2022 Rate Hikes":("2021-10-15","2022-07-15")}

def inr(x):
    s = str(int(round(abs(x)))); head, tail = s[:-3], s[-3:]
    parts = []
    while head: parts.insert(0, head[-2:]); head = head[:-2]
    return ("-" if x < 0 else "") + "₹" + ",".join(parts + [tail])

def symbol(t):
    t = t.strip().upper()
    return t if t.startswith("^") or t.endswith((".NS", ".BO")) else t + ".NS"

@st.cache_data(ttl=3600, show_spinner="Fetching prices…")
def prices(tickers, start):
    d = yf.download(list(tickers), start=start, auto_adjust=True, progress=False)["Close"]
    return d.to_frame(tickers[0]) if isinstance(d, pd.Series) else d

def stop(msg):
    st.error(msg); st.stop()

st.markdown("""<style>
[data-testid="stToolbar"],[data-testid="stToolbarActions"],footer{display:none!important}
.block-container{padding-top:3.5rem;max-width:1200px}
.hero{background:linear-gradient(120deg,#0B3B36,#0F766E 60%,#14B8A6);color:#fff;padding:28px 32px;border-radius:18px;margin-bottom:20px}
.hero h1{color:#fff;margin:0;padding:0;font-size:2.2rem}.hero p{margin:6px 0 0;opacity:.9}
[data-testid="stMetric"]{background:#fff;border:1px solid #D7E7E3;border-radius:14px;padding:14px 18px;box-shadow:0 2px 10px rgba(11,59,54,.06)}
[data-testid="stSidebar"]{border-right:1px solid #D7E7E3}
.stTabs [data-baseweb="tab-list"]{gap:6px;flex-wrap:wrap}
.stTabs [data-baseweb="tab"]{background:#E6F2EF;border-radius:999px;padding:4px 18px}
.stTabs [aria-selected="true"]{background:#0F766E;color:#fff}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none}
</style>
<div class="hero"><h1>RiskLens India</h1><p>Know the risk in your portfolio, in plain English.</p></div>""", unsafe_allow_html=True)
px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = ["#0F766E"]
with st.sidebar:
    st.header("Your portfolio")
    up = st.file_uploader("Upload CSV (columns: Stock, Weight %)", type="csv")
    if up and st.session_state.get("file") != up.file_id:
        st.session_state.file = up.file_id
        try:
            rows = pd.read_csv(up)[["Stock", "Weight %"]].dropna()
            rows["Weight %"] = rows["Weight %"].astype(float)
            account.load(rows.to_dict("records"))
        except (KeyError, ValueError):
            st.error("The CSV needs Stock and Weight % columns.")
    default = [{"Stock": k, "Weight %": v} for k, v in
               [("RELIANCE",25.0),("TCS",20),("HDFCBANK",25),("ITC",15),("SUNPHARMA",15)]]
    table = st.data_editor(pd.DataFrame(st.session_state.get("holdings", default)), num_rows="dynamic",
        use_container_width=True, key=f"ed{st.session_state.get('ver', 0)}")
    a = b = c = d = st
    amount = a.number_input("Investment (₹)", 1000, value=500000, step=10000)
    bench_name = b.selectbox("Benchmark", ["Nifty 50", "Sensex"])
    years = c.selectbox("History (years)", [1,2,3,5,10], index=2)
    rf = d.number_input("Risk-free rate %", 0.0, 20.0, 7.0) / 100
    account.panel(table.dropna().to_dict("records"))

table = table.dropna()
table = table[(table["Stock"].astype(str).str.strip() != "") & (table["Weight %"] > 0)]
if table.empty: stop("Add at least one stock with a weight above 0.")
w = table.assign(s=table["Stock"].astype(str).map(symbol)).groupby("s")["Weight %"].sum()
if len(w) > 30: stop("Please use 30 stocks or fewer.")
w = w / w.sum(); names = list(w.index)
bench = "^NSEI" if bench_name == "Nifty 50" else "^BSESN"
start = (pd.Timestamp.today() - pd.DateOffset(years=years)).strftime("%Y-%m-%d")
try:
    raw = prices(tuple(names + [bench]), start)
except Exception:
    stop("Could not reach the price provider. Please try again shortly.")
bad = [t for t in names + [bench] if t not in raw or raw[t].dropna().empty]
if bad: stop("No data found for " + ", ".join(bad) + ". Check the symbol.")
ret = raw[names + [bench]].dropna().pct_change().dropna()
if len(ret) < 120:
    stop(f"Only {len(ret)} common trading days (need 120). Shortest history: {raw.count().idxmin()}.")

R, rb = ret[names], ret[bench]
p = R @ w
vol = p.std() * np.sqrt(252)
sharpe = (p.mean() * 252 - rf) / vol
wealth = (1 + p).cumprod()
dd = wealth / wealth.cummax().clip(lower=1) - 1
mdd = dd.min()
beta = p.cov(rb) / rb.var()
q = p.quantile(0.05); var, cvar = -q, -p[p <= q].mean()
S = lambda x, lo, hi: 100 * np.clip((x - lo) / (hi - lo), 0, 1)
score = .3*S(vol,.10,.40) + .3*S(-mdd,.10,.55) + .2*S(beta,.6,1.4) + .2*S(var,.008,.035)
band = "Low" if score < 35 else "Moderate" if score < 60 else "High" if score < 80 else "Very High"
cov = R.cov() * 252
share = w * (cov @ w) / (w @ cov @ w)
corr = R.corr()
short = lambda t: t.replace(".NS", "")

for col, k, v in zip(st.columns(4), ["Risk score", "Risk level", "Investment", "Stocks"],
                     [f"{score:.0f} / 100", band, inr(amount), str(len(names))]):
    col.metric(k, v)
t1, t2, t3, t4, t5, t6 = st.tabs(["Risk Score","Heatmaps","Stress Test","Monte Carlo","In Plain Words","Pricing"])
with t1:
    st.plotly_chart(go.Figure(go.Indicator(mode="gauge+number", value=score, title={"text":band + " risk"},
        number={"valueformat":".0f"}, gauge={"axis":{"range":[0,100]}, "bar":{"color":"#12312C"},
        "steps":[{"range":r,"color":k} for r,k in [([0,35],"#BBE5C8"),([35,60],"#FBE7A1"),
        ([60,80],"#F8C291"),([80,100],"#F1A1A1")]]})), use_container_width=True)
    items = [("Annual volatility", f"{vol:.1%}", "How much the value swings in a year."),
        ("Max drawdown", f"{mdd:.1%} ({inr(mdd*amount)})", "Worst fall from a peak."),
        ("Beta", f"{beta:.2f}", "How strongly it moves with the market."),
        ("Sharpe ratio", f"{sharpe:.2f}", "Return earned for the risk taken."),
        ("1-day VaR 95%", f"{var:.2%} ({inr(var*amount)})", "Loss exceeded on about 1 day in 20."),
        ("1-day CVaR 95%", f"{cvar:.2%} ({inr(cvar*amount)})", "Average loss on those worst days.")]
    cols = st.columns(3)
    for i, (k, v, h) in enumerate(items): cols[i % 3].metric(k, v, help=h)
    st.plotly_chart(px.area(dd * 100, title="Drawdown over time (%)").update_layout(showlegend=False), use_container_width=True)
with t2:
    c_ = corr.rename(index=short, columns=short)
    st.plotly_chart(px.imshow(c_, text_auto=".2f", zmin=-1, zmax=1, color_continuous_scale="RdBu_r",
        title="Correlation between stocks"), use_container_width=True)
    t = pd.DataFrame({"Stock":[short(x) for x in names], "Weight":w.values, "Risk share":share.values,
        "Volatility":np.sqrt(np.diag(cov)), "Sector":[SECTORS.get(x.split(".")[0], "Other") for x in names]})
    t["Risk / weight"] = t["Risk share"] / t["Weight"]
    st.plotly_chart(px.treemap(t, path=["Stock"], values="Weight", color="Risk / weight",
        color_continuous_scale="RdYlGn_r", color_continuous_midpoint=1,
        hover_data={"Weight":":.1%","Risk share":":.1%","Volatility":":.1%"},
        title="Risk contribution (box size = weight)"), use_container_width=True)
    st.dataframe(t.style.format({k:"{:.1%}" for k in ["Weight","Risk share","Volatility"]} | {"Risk / weight":"{:.2f}"}), hide_index=True)
    g = t.groupby("Sector")[["Weight","Risk share"]].sum()
    g["Volatility"] = [(R[[n for n, s in zip(names, t.Sector) if s == sec]] @ w[(t.Sector == sec).values]
                        / g.Weight[sec]).std() * np.sqrt(252) for sec in g.index]
    st.plotly_chart(px.imshow(g * 100, text_auto=".1f", color_continuous_scale="RdYlGn_r", aspect="auto",
        title="Sector risk (%)"), use_container_width=True)
    for sec, x in g.Weight.items():
        if x > .40 and sec != "Other": st.warning(f"{sec} is {x:.0%} of the portfolio (above 40%).")
with t3:
    shock = st.slider("Custom market fall %", 5, 60, 20)
    falls = {"Custom shock": -shock / 100}
    try:
        h = prices((bench,), "2007-09-01")[bench].dropna()
        for n, (s, e) in CRASHES.items():
            x = h[s:e]
            if len(x) and x.index[0] <= pd.Timestamp(s) + pd.Timedelta(days=10):
                falls[n] = (x / x.cummax() - 1).min()
            else: st.info(f"No benchmark data for {n}.")
    except Exception:
        st.warning("Could not load crash history.")
    loss = pd.Series({n: max(beta * f, -1) for n, f in falls.items()})
    st.plotly_chart(px.bar(x=loss.index, y=-loss.values * 100, text=[inr(-v * amount) for v in loss],
        labels={"x":"","y":"Estimated loss %"}, color_discrete_sequence=["#C2410C"]), use_container_width=True)
    st.caption("Estimates are approximate; real crash betas are often higher.")
with t4:
    hz = st.select_slider("Horizon", ["1 month","3 months","6 months","1 year","3 years"], "1 year")
    limit = st.slider("Loss threshold %", 1, 50, 10) / 100
    n = dict(zip(["1 month","3 months","6 months","1 year","3 years"], [21,63,126,252,756]))[hz]
    paths = np.cumprod(1 + np.random.default_rng(42).choice(p.values, (10000, n)), axis=1) - 1
    end = paths[:, -1]
    for col, k, v in zip(st.columns(3), ["Worst 5%","Median","Best 5%"], np.percentile(end, [5,50,95])):
        col.metric(k, inr(v * amount), f"{v:.1%}", delta_color="off")
    st.metric(f"Chance of losing more than {limit:.0%}", f"{(end < -limit).mean():.1%}")
    fig = go.Figure([go.Scatter(y=y * 100, mode="lines", line={"width":.5,"color":"#A7C4BE"}) for y in paths[:40]])
    for pc, y in zip([5,50,95], np.percentile(paths, [5,50,95], axis=0)):
        fig.add_scatter(y=y * 100, name=f"{pc}th percentile", line={"width":3})
    fig.update_layout(showlegend=False, xaxis_title="Trading days", yaxis_title="Return %")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Based on resampling the portfolio's own historical returns; past performance does not guarantee future results.")
with t5:
    bad_month = min(var * np.sqrt(21), 1)
    lines = [f"Your portfolio risk is **{band}** ({score:.0f} out of 100).",
        f"In a bad month (about 1 in 20), the loss could be about {bad_month:.1%} ({inr(bad_month*amount)}) or more.",
        f"The worst historical fall was {-mdd:.1%} ({inr(-mdd*amount)}).",
        "It tends to fall more than the market." if beta > 1.1 else
        "It tends to fall less than the market." if beta < .9 else "It tends to move in line with the market."]
    lines += [f"{short(x)} is a main source of risk." for x in names if share[x] - w[x] > .10]
    if len(names) > 1:
        avg = corr.values[~np.eye(len(names), dtype=bool)].mean()
        lines.append("Diversification is weak: the stocks often move together." if avg > .6 else
            "Diversification is good." if avg < .3 else "Diversification is moderate.")
    else: lines.append("With one stock, there is no diversification.")
    lines.append("Return for the risk taken has been " + ("weak." if sharpe < .5 else "strong." if sharpe > 1 else "moderate."))
    for line in lines:
        with st.container(border=True): st.markdown(line)
    report = "RiskLens India report\n\n" + "\n".join("- " + x.replace("**", "") for x in lines)
    st.download_button("Download report", report, "risklens_report.txt")
with t6:
    st.caption("Planned plans. Payments are not live yet.")
    for col, (name, price, text) in zip(st.columns(3), [
        ("Free", "₹0", "Up to 5 stocks, risk score and heatmaps"),
        ("Retail Pro", "₹99–199 / month", "Unlimited stocks, all stress tests, reports, saved portfolios"),
        ("Adviser", "₹1,500–5,000 / month", "Multiple clients and branded reports")]):
        with col.container(border=True):
            st.subheader(name); st.markdown(f"**{price}**"); st.write(text)
