import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

st.set_page_config(
    page_title="국내 주식 대시보드",
    page_icon="📈",
    layout="wide"
)

# 국내 주요 주식 10개 (Yahoo Finance 티커)
STOCKS = {
    "삼성전자": "005930.KS",
    "SK하이닉스": "000660.KS",
    "LG에너지솔루션": "373220.KS",
    "삼성바이오로직스": "207940.KS",
    "현대차": "005380.KS",
    "NAVER": "035420.KS",
    "카카오": "035720.KS",
    "셀트리온": "068270.KS",
    "POSCO홀딩스": "005490.KS",
    "KB금융": "105560.KS",
}

st.title("📈 국내 주식 대시보드")
st.markdown("---")

# 사이드바 설정
with st.sidebar:
    st.header("⚙️ 설정")
    period_map = {
        "1개월": "1mo",
        "3개월": "3mo",
        "6개월": "6mo",
        "1년": "1y",
        "2년": "2y",
    }
    selected_period_label = st.selectbox("조회 기간", list(period_map.keys()), index=2)
    selected_period = period_map[selected_period_label]

    selected_stocks = st.multiselect(
        "종목 선택 (차트용)",
        list(STOCKS.keys()),
        default=["삼성전자", "SK하이닉스", "현대차"]
    )

    st.markdown("---")
    st.caption("데이터 출처: Yahoo Finance")


@st.cache_data(ttl=300)
def load_stock_data(period: str):
    """모든 종목의 현재 정보 + 히스토리 로드"""
    summary_rows = []
    histories = {}

    for name, ticker in STOCKS.items():
        try:
            t = yf.Ticker(ticker)
            hist = t.history(period=period)
            if hist.empty:
                continue
            histories[name] = hist

            latest = hist["Close"].iloc[-1]
            prev = hist["Close"].iloc[-2] if len(hist) >= 2 else latest
            change = latest - prev
            change_pct = (change / prev) * 100

            info = t.fast_info
            market_cap = getattr(info, "market_cap", None)
            volume = hist["Volume"].iloc[-1]

            summary_rows.append({
                "종목명": name,
                "티커": ticker,
                "현재가 (원)": int(latest),
                "전일 대비": round(change, 2),
                "등락률 (%)": round(change_pct, 2),
                "거래량": int(volume),
                "시가총액 (억)": int(market_cap / 1e8) if market_cap else "-",
            })
        except Exception:
            continue

    df_summary = pd.DataFrame(summary_rows)
    return df_summary, histories


with st.spinner("데이터를 불러오는 중..."):
    df_summary, histories = load_stock_data(selected_period)

# ── 요약 테이블 ──────────────────────────────────────────────
st.subheader("📊 종목 현황")


def color_change(val):
    if isinstance(val, (int, float)):
        if val > 0:
            return "color: #e84040; font-weight: bold"
        elif val < 0:
            return "color: #4070e8; font-weight: bold"
    return ""


styled = df_summary.style.applymap(
    color_change, subset=["전일 대비", "등락률 (%)"]
).format({
    "현재가 (원)": "{:,}",
    "전일 대비": "{:+,.2f}",
    "등락률 (%)": "{:+.2f}%",
    "거래량": "{:,}",
})

st.dataframe(styled, use_container_width=True, hide_index=True)

# ── KPI 카드 ────────────────────────────────────────────────
st.markdown("---")
st.subheader("🏆 주요 지표")

col1, col2, col3, col4 = st.columns(4)

top_gain = df_summary.loc[df_summary["등락률 (%)"].idxmax()]
top_loss = df_summary.loc[df_summary["등락률 (%)"].idxmin()]
highest_price = df_summary.loc[df_summary["현재가 (원)"].idxmax()]
most_volume = df_summary.loc[df_summary["거래량"].idxmax()]

col1.metric("📈 상승 1위", top_gain["종목명"], f"{top_gain['등락률 (%)']:+.2f}%")
col2.metric("📉 하락 1위", top_loss["종목명"], f"{top_loss['등락률 (%)']:+.2f}%")
col3.metric("💰 최고가", highest_price["종목명"], f"{highest_price['현재가 (원)']:,}원")
col4.metric("🔥 거래량 1위", most_volume["종목명"], f"{most_volume['거래량']:,}")

# ── 등락률 바 차트 ───────────────────────────────────────────
st.markdown("---")
st.subheader("📉 등락률 비교")

bar_colors = ["#e84040" if v >= 0 else "#4070e8" for v in df_summary["등락률 (%)"]]
fig_bar = go.Figure(go.Bar(
    x=df_summary["종목명"],
    y=df_summary["등락률 (%)"],
    marker_color=bar_colors,
    text=[f"{v:+.2f}%" for v in df_summary["등락률 (%)"]],
    textposition="outside",
))
fig_bar.update_layout(
    yaxis_title="등락률 (%)",
    xaxis_title="",
    height=380,
    margin=dict(t=20, b=20),
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
)
st.plotly_chart(fig_bar, use_container_width=True)

# ── 주가 추이 라인 차트 ──────────────────────────────────────
st.markdown("---")
st.subheader("📈 주가 추이 (종가 기준)")

if selected_stocks:
    fig_line = go.Figure()
    for name in selected_stocks:
        if name in histories:
            hist = histories[name]["Close"]
            # 기준 정규화 (첫날 = 100)
            normalized = hist / hist.iloc[0] * 100
            fig_line.add_trace(go.Scatter(
                x=normalized.index,
                y=normalized.values,
                name=name,
                mode="lines",
                line=dict(width=2),
            ))
    fig_line.update_layout(
        yaxis_title="상대 수익률 (시작일=100)",
        xaxis_title="날짜",
        height=430,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=40, b=20),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    fig_line.update_xaxes(showgrid=True, gridcolor="rgba(128,128,128,0.15)")
    fig_line.update_yaxes(showgrid=True, gridcolor="rgba(128,128,128,0.15)")
    st.plotly_chart(fig_line, use_container_width=True)
else:
    st.info("사이드바에서 차트에 표시할 종목을 선택하세요.")

# ── 캔들스틱 차트 ────────────────────────────────────────────
st.markdown("---")
st.subheader("🕯️ 캔들스틱 차트")

candle_stock = st.selectbox("종목 선택", list(STOCKS.keys()), key="candle")
if candle_stock in histories:
    hist = histories[candle_stock]
    fig_candle = go.Figure(go.Candlestick(
        x=hist.index,
        open=hist["Open"],
        high=hist["High"],
        low=hist["Low"],
        close=hist["Close"],
        increasing_line_color="#e84040",
        decreasing_line_color="#4070e8",
    ))
    fig_candle.update_layout(
        title=f"{candle_stock} 캔들스틱 ({selected_period_label})",
        yaxis_title="가격 (원)",
        xaxis_rangeslider_visible=False,
        height=450,
        margin=dict(t=50, b=20),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    fig_candle.update_xaxes(showgrid=True, gridcolor="rgba(128,128,128,0.15)")
    fig_candle.update_yaxes(showgrid=True, gridcolor="rgba(128,128,128,0.15)")
    st.plotly_chart(fig_candle, use_container_width=True)

# ── 거래량 차트 ──────────────────────────────────────────────
st.markdown("---")
st.subheader("📦 거래량 비교")

fig_vol = px.bar(
    df_summary,
    x="종목명",
    y="거래량",
    color="등락률 (%)",
    color_continuous_scale=["#4070e8", "#cccccc", "#e84040"],
    color_continuous_midpoint=0,
    text_auto=True,
)
fig_vol.update_layout(
    height=380,
    margin=dict(t=20, b=20),
    coloraxis_colorbar=dict(title="등락률(%)"),
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
)
st.plotly_chart(fig_vol, use_container_width=True)

st.caption(f"마지막 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 데이터는 5분마다 자동 갱신됩니다.")
