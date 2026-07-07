# 미국 기술 우량주 눌림목 스크리너

우량 IT 종목 중 여러 악재로 자기 역사 대비 저평가된 후보를 추리는 도구.
**매수 추천이 아니라 후보 압축 도구**이며, 악재의 성격(일시적 vs 구조적) 판단은 사람이 합니다.

## 구조

```
run_scan.py            실행 진입점
app.py                 Streamlit 대시보드
screener/
  config.py            모든 필터 수치 (여기만 고치면 됨)
  universe.py          1단계: 우량 유니버스 (주 1회)
  per_band.py          자기 5년 PER 밴드 근사 계산
  scan.py              2단계: 저평가 스캔 + 3단계: 밸류트랩 플래그 (매일)
data/                  결과 JSON 저장
```

## 사용법

```bash
pip install -r requirements.txt

python run_scan.py all        # 최초 1회: 유니버스 + 스캔 (30분~1시간 소요)
python run_scan.py scan       # 매일 장 전: 스캔만
python run_scan.py universe   # 주 1회: 유니버스 갱신

streamlit run app.py          # 대시보드
```

## 점수 체계 (100점 만점)

| 신호 | 가중치 | 기준 |
|---|---|---|
| 자기 5년 PER 밴드 위치 | 40 | 하위 25% 구간부터 신호 |
| 52주 고점 대비 낙폭 | 30 | 20% 이상부터 신호 |
| 애널리스트 목표가 괴리 | 30 | 15% 이상부터 신호 |

⚠️ 플래그: 이익전망하향(fwd PER > trailing PER), 성장둔화(매출 성장 감속), 커버리지부족

## 알아둘 것

- **PER 밴드는 근사치**: yfinance 연간 재무제표(최대 4년)로 EPS 타임라인을 만들어 계산.
  정밀도가 필요해지면 `per_band.py`만 FMP 등 유료 API로 교체하면 됨.
- **yfinance 속도 제한**: 종목당 0.3초 대기를 넣어둠. 전체 스캔은 시간이 걸리니
  cron/작업 스케줄러로 장 전 자동 실행 권장.
- **Streamlit Cloud 배포**: GitHub에 올리고 share.streamlit.io 연결하면 폰에서 접속 가능.
  단, 스캔 배치는 Cloud에서 돌지 않으므로 GitHub Actions 스케줄로 `run_scan.py`를 돌려
  결과 JSON을 커밋하는 방식을 추천 (Actions 워크플로우는 다음 단계에서).

## 면책

교육/개인 연구용. 어떤 지표 조합도 수익을 보장하지 않으며, 투자 판단과 책임은 본인에게 있습니다.
