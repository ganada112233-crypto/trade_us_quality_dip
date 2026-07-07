"""
자기 역사 대비 PER 밴드 계산.

yfinance는 과거 PER 히스토리를 직접 주지 않으므로,
연간 순이익 ÷ 발행주식수로 EPS 타임라인을 만들고
일별 주가에 forward-fill해서 근사 PER 시계열을 구성합니다.

⚠️ 근사치입니다. yfinance 연간 재무제표는 최대 4년치라
   실질 밴드는 4~5년 구간이며, EPS는 연 단위로만 갱신됩니다.
   더 정밀한 밴드가 필요해지면 FMP 등 유료 API의
   historical valuation 엔드포인트로 교체하세요.
"""
import numpy as np
import pandas as pd
import yfinance as yf


def compute_per_percentile(ticker: str, years: int = 5) -> dict | None:
    """
    현재 PER이 자기 과거 밴드에서 몇 퍼센타일에 있는지 계산.
    반환: {"current_per", "percentile", "band_low", "band_high"} 또는 None
    """
    try:
        tk = yf.Ticker(ticker)

        # 연간 순이익 → 연도별 EPS 타임라인
        income = tk.income_stmt  # 열: 회계연도 종료일 (최신이 앞)
        if income is None or income.empty or "Net Income" not in income.index:
            return None
        net_income = income.loc["Net Income"].dropna()

        shares = tk.info.get("sharesOutstanding")
        if not shares or shares <= 0:
            return None

        eps_by_date = (net_income / shares).sort_index()  # 과거→최신
        eps_by_date = eps_by_date[eps_by_date > 0]  # 적자 연도는 PER 무의미
        if len(eps_by_date) < 2:
            return None

        # 일별 종가에 해당 시점의 최신 확정 EPS를 매핑
        prices = tk.history(period=f"{years}y")["Close"]
        if prices.empty:
            return None
        prices.index = prices.index.tz_localize(None)

        eps_series = pd.Series(index=prices.index, dtype=float)
        for report_date, eps in eps_by_date.items():
            eps_series.loc[eps_series.index >= pd.Timestamp(report_date)] = eps
        # 첫 보고일 이전 구간은 가장 오래된 EPS로 소급
        eps_series = eps_series.bfill()

        per_series = (prices / eps_series).replace([np.inf, -np.inf], np.nan).dropna()
        if len(per_series) < 200:  # 표본 부족
            return None

        current_per = float(per_series.iloc[-1])
        percentile = float((per_series < current_per).mean() * 100)

        return {
            "current_per": round(current_per, 1),
            "percentile": round(percentile, 1),
            "band_low": round(float(per_series.quantile(0.10)), 1),
            "band_high": round(float(per_series.quantile(0.90)), 1),
        }
    except Exception:
        return None
