"""
실행 진입점.

  python run_scan.py universe   # 우량 유니버스 갱신 (주 1회)
  python run_scan.py scan       # 저평가 스캔 (매일 장 전)
  python run_scan.py all        # 둘 다
"""
import os
import sys

from screener import config
from screener.scan import scan
from screener.universe import build_universe

os.makedirs(config.DATA_DIR, exist_ok=True)

cmd = sys.argv[1] if len(sys.argv) > 1 else "scan"

if cmd in ("universe", "all"):
    build_universe()
if cmd in ("scan", "all"):
    if not os.path.exists(config.UNIVERSE_FILE):
        print("유니버스 파일이 없어 먼저 생성합니다.")
        build_universe()
    scan()
