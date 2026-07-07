"""
스크리너 설정 — 필터 수치는 전부 여기서 조정합니다.
"""

# ── 1단계: 우량 유니버스 필터 ──────────────────────────────
TARGET_SECTORS = {
    "Technology",
    "Communication Services",
    "Consumer Cyclical",  # 아마존류 IT성 소비재 (별도 화이트리스트로 제한)
}

# Consumer Cyclical은 전부 받으면 리테일이 섞이므로 화이트리스트만 허용
CONSUMER_TECH_WHITELIST = {"AMZN", "TSLA", "ABNB", "UBER", "DASH", "BKNG", "EBAY"}

MIN_MARKET_CAP = 10_000_000_000     # 시총 100억 달러 이상 (중대형 포함)
MIN_OPERATING_MARGIN = 0.15         # 영업이익률 15% 이상
MIN_REVENUE_GROWTH = 0.0            # 최근 매출 YoY 역성장 종목 제외

# ── 2단계: 저평가 신호 ────────────────────────────────────
PER_BAND_YEARS = 5                  # 자기 PER 밴드 계산 기간 (연)
PER_BAND_PERCENTILE_MAX = 25        # 밴드 하위 25% 구간이면 신호
MIN_DRAWDOWN = 0.20                 # 52주 고점 대비 낙폭 20% 이상
MIN_TARGET_GAP = 0.15               # 애널리스트 평균 목표가 대비 15%+ 괴리

# 점수 가중치 (합계 100)
WEIGHT_PER_BAND = 40                # 자기 역사 대비 얼마나 싼가
WEIGHT_DRAWDOWN = 30                # 고점 대비 얼마나 빠졌나
WEIGHT_TARGET_GAP = 30              # 목표가 대비 괴리

TOP_N = 10                          # 최종 출력 종목 수

# ── 데이터 경로 ───────────────────────────────────────────
DATA_DIR = "data"
UNIVERSE_FILE = f"{DATA_DIR}/universe.json"
RESULTS_FILE = f"{DATA_DIR}/scan_results.json"

# S&P500 위키피디아 스크래핑 실패 시 사용할 시드 티커
FALLBACK_TICKERS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AVGO", "ORCL",
    "CRM", "ADBE", "AMD", "INTC", "QCOM", "TXN", "IBM", "NOW", "INTU", "MU",
    "AMAT", "LRCX", "KLAC", "ADI", "SNPS", "CDNS", "PANW", "CRWD", "FTNT",
    "NFLX", "DIS", "CMCSA", "TMUS", "VZ", "T", "UBER", "ABNB", "BKNG",
    "PYPL", "SQ", "SHOP", "SNOW", "DDOG", "NET", "ZS", "MDB", "TEAM",
    "WDAY", "ADSK", "ANSS", "MRVL", "NXPI", "ON", "MCHP", "SWKS", "QRVO",
    "AKAM", "EA", "TTWO", "RBLX", "SPOT", "PINS", "SNAP", "DASH", "EBAY",
]
