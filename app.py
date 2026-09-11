"""
우량주 눌림목 스크리너 대시보드 (Streamlit)

  streamlit run app.py
"""
import json
import os

import pandas as pd
import streamlit as st

from screener import config
from screener.scan import scan
from screener.universe import build_universe

st.set_page_config(page_title="우량주 눌림목 스크리너", page_icon="📉", layout="wide")

st.title("📉 미국 기술 우량주 눌림목 스크리너")
st.caption("우량 유니버스 → 자기 PER 밴드·낙폭·목표가 괴리 점수화 → 밸류트랩 플래그")


@st.cache_data(ttl=300)
def load_results():
    if not os.path.exists(config.RESULTS_FILE):
        return None
    with open(config.RESULTS_FILE) as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def load_chart(ticker: str):
    import yfinance as yf
    hist = yf.Ticker(ticker).history(period="2y")["Close"]
    hist.index = hist.index.tz_localize(None)
    return hist


refresh_universe = st.checkbox(
    "우량주 목록도 최신 자료로 다시 선별", value=False,
    help="전체 종목의 재무 정보를 다시 조회하므로 시간이 더 걸립니다. 목록이 없으면 자동 생성합니다.",
)
st.caption("스캔 시 제공처의 최신 시세·재무·목표가를 조회합니다. 시세가 지연될 수 있으며 재무·목표가는 최근 발표 자료입니다.")
if st.button("🔎 지금 스캔", type="primary"):
    progress = st.progress(0, text="스캔 준비 중…")
    try:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        if refresh_universe or not os.path.exists(config.UNIVERSE_FILE):
            progress.progress(0, text="우량주 목록을 최신 자료로 선별 중…")
            build_universe()
        scan(progress=lambda done, total, ticker: progress.progress(
            done / total, text=f"{ticker} 조회 완료 ({done}/{total})"
        ))
    except Exception as e:
        st.error(f"스캔 실패: {e}")
    else:
        load_results.clear()
        load_chart.clear()
        st.success("최신 자료로 스캔을 완료했습니다.")
    finally:
        progress.empty()

data = load_results()
if data is None:
    st.info("저장된 결과가 없습니다. 위의 ‘지금 스캔’을 눌러 시작하세요.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("마지막 스캔", data["scanned_at"][:16].replace("T", " "))
c2.metric("유니버스", f"{data['universe_count']}개")
c3.metric("후보 종목", f"{data['candidate_count']}개")
c4.metric("유니버스 갱신", data["universe_updated_at"][:10])
st.caption(f"스캔 완료 시각: {data['scanned_at']} · 데이터 제공: Yahoo Finance")
if data.get("failures"):
    st.warning(f"{len(data['failures'])}개 종목 조회 실패 — 일부 종목이 결과에서 누락되었습니다.")
    with st.expander("조회 실패 종목"):
        st.dataframe(pd.DataFrame(data["failures"]), hide_index=True)

show_all = st.toggle("상위 10개 외 전체 후보 보기", value=False)
rows = data["all_results"] if show_all else data["results"]

if not rows:
    st.info("현재 기준을 충족하는 후보가 없습니다. config.py에서 기준을 완화해보세요.")
    st.stop()

df = pd.DataFrame(rows)
df_view = df[
    ["ticker", "name", "score", "price", "drawdown", "per_percentile",
     "per_current", "per_band", "target_gap", "signals", "flags"]
].rename(columns={
    "ticker": "티커", "name": "종목명", "score": "점수", "price": "현재가($)",
    "drawdown": "고점대비 낙폭(%)", "per_percentile": "PER 밴드 위치(%ile)",
    "per_current": "현재 PER", "per_band": "5y PER 밴드",
    "target_gap": "목표가 괴리(%)", "signals": "충족 신호", "flags": "⚠️ 플래그",
})
st.dataframe(df_view, use_container_width=True, hide_index=True)

st.divider()
st.subheader("종목 상세")

sel = st.selectbox("차트 볼 종목", [r["ticker"] for r in rows])
row = next(r for r in rows if r["ticker"] == sel)

left, right = st.columns([2, 1])
with left:
    try:
        st.line_chart(load_chart(sel))
    except Exception as e:
        st.error(f"차트 로드 실패: {e}")
with right:
    st.markdown(f"### {row['name']} ({sel})")
    st.markdown(f"**점수** {row['score']} / 100")
    st.markdown(f"**낙폭** 고점 대비 -{row['drawdown']}%")
    if row["per_percentile"] is not None:
        st.markdown(
            f"**PER** {row['per_current']} "
            f"(5년 밴드 {row['per_band']}의 하위 {row['per_percentile']}%)"
        )
    st.markdown(f"**목표가 괴리** +{row['target_gap']}%")
    if row["flags"]:
        st.warning("⚠️ " + " · ".join(row["flags"]) + " — 싼 이유가 있을 수 있습니다. 뉴스 확인 필수.")
    else:
        st.success("자동 탐지된 경고 플래그 없음 (뉴스 확인은 여전히 필요)")

st.divider()
st.caption(
    "이 도구는 후보를 압축할 뿐, 매수 추천이 아닙니다. "
    "악재가 일시적인지 구조적인지는 반드시 직접 판단하세요."
)
