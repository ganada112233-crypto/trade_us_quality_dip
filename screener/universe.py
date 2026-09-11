"""
1단계: 우량 유니버스 구축 (주 1회 실행 권장)

S&P500 구성종목에서 IT/커뮤니케이션 섹터를 추출하고
시총·수익성·성장성 필터를 통과한 종목만 유니버스에 담습니다.
"""
import json
import time
from datetime import datetime

import pandas as pd
import yfinance as yf

from . import config


def fetch_sp500_tickers() -> list[str]:
    """위키피디아에서 S&P500 구성종목을 가져온다. 실패 시 시드 리스트 사용."""
    try:
        tables = pd.read_html(
            "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
        )
        df = tables[0]
        tickers = df["Symbol"].str.replace(".", "-", regex=False).tolist()
        print(f"  S&P500 구성종목 {len(tickers)}개 로드")
        return tickers
    except Exception as e:
        print(f"  위키피디아 로드 실패({e}) → 시드 리스트 사용")
        return list(config.FALLBACK_TICKERS)


def passes_quality_filter(info: dict, ticker: str) -> tuple[bool, str]:
    """우량 필터 통과 여부와 사유를 반환."""
    sector = info.get("sector", "")
    if sector not in config.TARGET_SECTORS:
        return False, f"섹터 제외({sector})"
    if sector == "Consumer Cyclical" and ticker not in config.CONSUMER_TECH_WHITELIST:
        return False, "소비재 화이트리스트 외"

    mcap = info.get("marketCap") or 0
    if mcap < config.MIN_MARKET_CAP:
        return False, f"시총 미달({mcap/1e9:.0f}B)"

    op_margin = info.get("operatingMargins")
    fcf = info.get("freeCashflow")
    # 영업이익률 기준 미달이어도 FCF 흑자면 통과 (성장주 배려)
    if (op_margin is None or op_margin < config.MIN_OPERATING_MARGIN) and (
        fcf is None or fcf <= 0
    ):
        return False, f"수익성 미달(마진 {op_margin}, FCF {fcf})"

    rev_growth = info.get("revenueGrowth")
    if rev_growth is not None and rev_growth < config.MIN_REVENUE_GROWTH:
        return False, f"매출 역성장({rev_growth:.1%})"

    return True, "통과"


def build_universe(tickers: list[str] | None = None) -> list[dict]:
    """전체 후보를 돌며 우량 필터를 적용하고 유니버스를 저장."""
    if tickers is None:
        tickers = fetch_sp500_tickers()
        # 시드 리스트에만 있는 종목(비 S&P500)도 합류
        tickers = sorted(set(tickers) | set(config.FALLBACK_TICKERS))

    universe = []
    fetched = 0
    print(f"우량 필터 검사 시작: {len(tickers)}개 종목")
    for i, t in enumerate(tickers, 1):
        try:
            info = yf.Ticker(t).info
            if not info or not info.get("marketCap"):
                raise ValueError("시가총액 데이터 없음")
            fetched += 1
        except Exception as e:
            print(f"  [{i}/{len(tickers)}] {t}: 조회 실패 ({e})")
            continue

        ok, reason = passes_quality_filter(info, t)
        if ok:
            universe.append(
                {
                    "ticker": t,
                    "name": info.get("shortName", t),
                    "sector": info.get("sector"),
                    "market_cap": info.get("marketCap"),
                    "operating_margin": info.get("operatingMargins"),
                    "revenue_growth": info.get("revenueGrowth"),
                }
            )
            print(f"  [{i}/{len(tickers)}] {t}: ✓ 유니버스 편입")
        time.sleep(0.3)  # yfinance 속도 제한 완화

    if fetched == 0:
        raise RuntimeError("우량주 목록 조회에 실패했습니다. 기존 목록을 유지합니다.")

    payload = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "count": len(universe),
        "stocks": universe,
    }
    with open(config.UNIVERSE_FILE, "w") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"유니버스 저장 완료: {len(universe)}개 → {config.UNIVERSE_FILE}")
    return universe


def load_universe() -> dict:
    with open(config.UNIVERSE_FILE) as f:
        return json.load(f)
