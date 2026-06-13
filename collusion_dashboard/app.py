from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from collusion_core import merge_market_data, rolling_risk, summarize_risk
from data_sources import load_fao_product, load_korea_local, load_kosis

try:
    from streamlit_autorefresh import st_autorefresh
except Exception:
    st_autorefresh = None


APP_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = APP_DIR / "data"


st.set_page_config(page_title="담합 의심 실시간 대시보드", layout="wide")


@st.cache_data(show_spinner=False, ttl=300)
def load_market(product: str, fao_source: str, korea_source: str, kosis_config: dict | None) -> pd.DataFrame:
    global_df = load_fao_product(fao_source, product)
    if kosis_config and kosis_config.get("api_key") and kosis_config.get("params"):
        korea_df = load_kosis(kosis_config["api_key"], kosis_config["base_url"], kosis_config["params"])
    else:
        korea_df = load_korea_local(korea_source)
    return merge_market_data(global_df, korea_df)


def probability_color(value: float) -> str:
    if value >= 70:
        return "#d62728"
    if value >= 40:
        return "#f2a900"
    return "#2ca02c"


def draw_price_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Global_norm"], name="국제 원재료 지수", mode="lines+markers"))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Korea_norm"], name="국내 소비자물가지수", mode="lines+markers"))
    fig.update_layout(
        height=430,
        margin=dict(l=20, r=20, t=40, b=20),
        yaxis_title="정규화 지수",
        xaxis_title="월",
        hovermode="x unified",
    )
    return fig


def draw_risk_chart(risk_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=risk_df["Date"],
            y=risk_df["Probability"],
            name="담합 의심 점수",
            mode="lines+markers",
            line=dict(color="#d62728", width=3),
        )
    )
    fig.add_hrect(y0=70, y1=100, fillcolor="#ffdddd", opacity=0.45, line_width=0)
    fig.add_hrect(y0=40, y1=70, fillcolor="#fff0cc", opacity=0.45, line_width=0)
    fig.update_layout(
        height=430,
        margin=dict(l=20, r=20, t=40, b=20),
        yaxis_title="의심 점수",
        xaxis_title="월",
        yaxis=dict(range=[0, 100]),
        hovermode="x unified",
    )
    return fig


st.title("담합 의심 실시간 대시보드")
st.caption(
    "국제 원재료 가격과 국내 소비자물가지수의 괴리, 상관 약화, 이상치를 기반으로 "
    "조사 우선순위 점수를 계산합니다."
)

with st.sidebar:
    st.header("데이터 설정")
    product_label = st.radio("품목", ["밀가루", "설탕"], horizontal=True)
    product = "flour" if product_label == "밀가루" else "sugar"

    default_fao = str(DEFAULT_DATA_DIR / "FAO_Data.csv")
    default_korea = str(DEFAULT_DATA_DIR / ("korea_data_flour.csv" if product == "flour" else "korea_data_sugar.csv"))

    fao_source = st.text_input("FAO CSV/Excel/HTML URL 또는 파일 경로", value=default_fao)
    korea_source = st.text_input("국내 CPI CSV/Excel/HTML URL 또는 파일 경로", value=default_korea)

    with st.expander("KOSIS OpenAPI 사용"):
        api_key = st.text_input("KOSIS API Key", type="password")
        base_url = st.text_input("KOSIS API URL", value="https://kosis.kr/openapi/Param/statisticsParameterData.do")
        params = st.text_area(
            "KOSIS 품목 파라미터",
            height=100,
            placeholder="orgId=...&tblId=...&itmId=...&objL1=...&prdSe=M&newEstPrdCnt=60",
        )

    st.header("모델 설정")
    refresh_seconds = st.slider("자동 갱신 주기(초)", 30, 1800, 300, 30)
    window_months = st.slider("Rolling 분석 기간(개월)", 6, 36, 18)
    max_lag = st.slider("최대 가격 반영 지연(개월)", 0, 12, 6)

    if st.button("캐시 초기화 후 새로고침"):
        st.cache_data.clear()
        st.rerun()

if st_autorefresh is not None:
    st_autorefresh(interval=refresh_seconds * 1000, key="data_refresh")
else:
    st.info("자동 갱신을 쓰려면 `streamlit-autorefresh`를 설치하세요. 현재는 수동 새로고침으로 동작합니다.")

kosis_config = {"api_key": api_key, "base_url": base_url, "params": params}

try:
    df = load_market(product, fao_source, korea_source, kosis_config)
except Exception as exc:
    st.error(f"데이터를 불러오지 못했습니다: {exc}")
    st.stop()

if len(df) < 4:
    st.warning("분석 가능한 공통 월 데이터가 너무 적습니다.")
    st.dataframe(df, use_container_width=True)
    st.stop()

risk_df = rolling_risk(df, window_months=window_months, max_lag=max_lag)
summary = summarize_risk(df.tail(window_months), max_lag=max_lag)
latest_date = df["Date"].max().strftime("%Y-%m")

col1, col2, col3, col4 = st.columns(4)
col1.metric("현재 담합 의심 점수", f"{summary.probability:.2f} / 100", summary.level)
col2.metric("최적 지연", f"{summary.best_lag}개월")
col3.metric("최대 상관계수", f"{summary.best_corr:.3f}")
col4.metric("최근 데이터", latest_date)

gauge = go.Figure(
    go.Indicator(
        mode="gauge+number",
        value=summary.probability,
        number={"suffix": " / 100"},
        gauge={
            "axis": {"range": [0, 100]},
            "bar": {"color": probability_color(summary.probability)},
            "steps": [
                {"range": [0, 40], "color": "#e8f5e9"},
                {"range": [40, 70], "color": "#fff8e1"},
                {"range": [70, 100], "color": "#ffebee"},
            ],
        },
    )
)
gauge.update_layout(height=260, margin=dict(l=20, r=20, t=20, b=20))
st.plotly_chart(gauge, use_container_width=True)

left, right = st.columns(2)
with left:
    st.subheader("국제 가격 vs 국내 가격")
    st.plotly_chart(draw_price_chart(df), use_container_width=True)

with right:
    st.subheader("Rolling 담합 의심 점수")
    st.plotly_chart(draw_risk_chart(risk_df), use_container_width=True)

st.subheader("최근 위험 신호")
view = df.merge(risk_df, on="Date", how="left")
view = view[["Date", "Global", "Korea", "gap", "pass_through_gap", "Probability", "Level"]].tail(24)
view["Date"] = view["Date"].dt.strftime("%Y-%m")
st.dataframe(view.sort_values("Date", ascending=False), use_container_width=True, hide_index=True)

st.caption(
    "이 점수는 조사 우선순위 지표이며 법적 의미의 담합 판정이 아닙니다. "
    "입찰자료, 기업 관계망, 공정위 사건 이력과 함께 검토해야 합니다."
)
