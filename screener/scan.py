"""
2단계: 저평가 신호 스캔 + 3단계: 밸류트랩 경고 플래그 (매일 실행)

유니버스 종목마다:
  - 자기 PER 밴드 퍼센타일 (낮을수록 좋음)
  - 52주 고점 대비 낙폭
  - 애널리스트 평균 목표가 대비 괴리율
를 계산해 점수화하고, 경고 플래그를 붙여 상위 N개를 저장합니다.
"""
import json
import time
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import yfinance as yf

from . import config
from .per_band import compute_per_percentile
from .universe import load_universe


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def score_stock(per_pct: float | None, drawdown: float, target_gap: float) -> float:
    """세 신호를 0~100 점수로 합산. 신호가 없으면 해당 항목 0점."""
    s = 0.0
    if per_pct is not None:
        # 퍼센타일 0 → 만점, 50 이상 → 0점
        s += config.WEIGHT_PER_BAND * _clamp((50 - per_pct) / 50, 0, 1)
    # 낙폭 20% → 0점 시작, 50% 이상 → 만점
    s += config.WEIGHT_DRAWDOWN * _clamp((drawdown - 0.20) / 0.30, 0, 1)
    # 괴리 15% → 0점 시작, 50% 이상 → 만점
    s += config.WEIGHT_TARGET_GAP * _clamp((target_gap - 0.15) / 0.35, 0, 1)
    return round(s, 1)


def detect_flags(info: dict, tk: yf.Ticker) -> list[str]:
    """밸류트랩 경고 플래그. 판단은 사람이 하되, 프로그램은 표시만."""
    flags = []

    # ① 이익 전망 하향: forward PER > trailing PER이면 EPS 감소 전망
    fpe, tpe = info.get("forwardPE"), info.get("trailingPE")
    if fpe and tpe and fpe > tpe * 1.05:
        flags.append("이익전망하향")

    # ② 매출 성장 둔화: 연간 매출 성장률이 연속 감속
    try:
        income = tk.income_stmt
        rev = income.loc["Total Revenue"].dropna().sort_index()
        if len(rev) >= 3:
            g = rev.pct_change().dropna()
            if len(g) >= 2 and g.iloc[-1] < g.iloc[-2] and g.iloc[-1] < 0.05:
                flags.append("성장둔화")
    except Exception:
        pass

    # ③ 애널리스트 이탈: 커버 애널리스트가 극단적으로 적음
    n = info.get("numberOfAnalystOpinions")
    if n is not None and n < 5:
        flags.append("커버리지부족")

    return flags


def scan(progress=None) -> list[dict]:
    uni = load_universe()
    stocks = uni["stocks"]
    print(f"스캔 시작: 유니버스 {len(stocks)}개 (갱신 {uni['updated_at']})")

    results = []
    failures = []
    checked = 0
    for i, s in enumerate(stocks, 1):
        t = s["ticker"]
        try:
            tk = yf.Ticker(t)
            info = tk.info

            price = info.get("currentPrice") or info.get("regularMarketPrice")
            high52 = info.get("fiftyTwoWeekHigh")
            target = info.get("targetMeanPrice")
            if not price or not high52:
                raise ValueError("현재가 또는 52주 고점 데이터 없음")

            checked += 1

            drawdown = 1 - price / high52
            target_gap = (target / price - 1) if target else 0.0

            band = compute_per_percentile(t, config.PER_BAND_YEARS)
            per_pct = band["percentile"] if band else None

            # 세 신호 중 최소 하나는 기준 충족해야 후보
            hits = []
            if per_pct is not None and per_pct <= config.PER_BAND_PERCENTILE_MAX:
                hits.append("PER밴드하단")
            if drawdown >= config.MIN_DRAWDOWN:
                hits.append("고점대비낙폭")
            if target_gap >= config.MIN_TARGET_GAP:
                hits.append("목표가괴리")
            if not hits:
                continue

            results.append(
                {
                    "ticker": t,
                    "name": s["name"],
                    "sector": s["sector"],
                    "price": round(price, 2),
                    "drawdown": round(drawdown * 100, 1),
                    "target_gap": round(target_gap * 100, 1),
                    "per_current": band["current_per"] if band else None,
                    "per_percentile": per_pct,
                    "per_band": f"{band['band_low']}~{band['band_high']}" if band else None,
                    "score": score_stock(per_pct, drawdown, target_gap),
                    "signals": hits,
                    "flags": detect_flags(info, tk),
                }
            )
            print(f"  [{i}/{len(stocks)}] {t}: 후보 (점수 {results[-1]['score']})")
        except Exception as e:
            failures.append({"ticker": t, "reason": str(e)})
            print(f"  [{i}/{len(stocks)}] {t}: 오류 ({e})")
        finally:
            if progress:
                progress(i, len(stocks), t)
            time.sleep(0.3)

    if stocks and checked == 0:
        raise RuntimeError("모든 종목의 시세 조회에 실패했습니다. 기존 결과를 유지합니다.")

    results.sort(key=lambda r: r["score"], reverse=True)
    top = results[: config.TOP_N]

    payload = {
        "scanned_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "universe_updated_at": uni["updated_at"],
        "universe_count": uni["count"],
        "candidate_count": len(results),
        "checked_count": checked,
        "failures": failures,
        "results": top,
        "all_results": results,  # 대시보드에서 전체 열람용
    }
    destination = Path(config.RESULTS_FILE)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination.parent,
                                delete=False) as f:
            temporary = Path(f.name)
            json.dump(payload, f, ensure_ascii=False, indent=2)
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(f"스캔 완료: 후보 {len(results)}개, 상위 {len(top)}개 저장 → {config.RESULTS_FILE}")
    return top
