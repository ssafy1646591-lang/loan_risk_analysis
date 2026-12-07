"""전체 파이프라인을 순서대로 실행한다: 원자료 → DB 적재 → 품질 점검 → SQL 분석 → 노트북

    source .venv/bin/activate     # 가상환경 켜기 (처음 한 번)
    python run_all.py             # 전체 실행 (약 25초)
    python run_all.py check       # 원하는 단계만: fetch / data / check / analysis / notebooks

품질 점검(check)이 하나라도 실패하면 그 자리에서 멈추고, 뒤의 분석은 실행하지 않는다.
→ 틀린 데이터로 결과 CSV·그래프·보고서가 만들어지는 것을 막기 위해서.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable          # 지금 이 파일을 실행한 파이썬 (= 가상환경의 파이썬)

NOTEBOOKS = [
    "notebooks/01_data_quality_eda.ipynb",
    "notebooks/02_delinquency_analysis.ipynb",
    "notebooks/03_early_warning_model.ipynb",
]

# 단계 이름 → 실행할 명령
STEPS = {
    "fetch": [PY, "scripts/fetch_hf_data.py"],                 # 주택금융공사에서 원자료 다시 받기 (보통 생략)
    "data": [PY, "scripts/load_to_sqlite.py"],                 # CSV → SQLite 테이블 3개
    "check": [PY, "scripts/check_quality.py"],                 # SQL 품질 점검 12개
    "analysis": [PY, "scripts/run_analysis.py"],               # sql/00~04, 06 → 결과 CSV, 그래프
    "notebooks": [PY, "-m", "jupyter", "nbconvert", "--to", "notebook",
                  "--execute", "--inplace", *NOTEBOOKS],       # 노트북 01~03 실행, 결과를 노트북에 저장
}
DEFAULT = ["data", "check", "analysis", "notebooks"]           # fetch는 원자료가 이미 있으므로 기본에서 뺌


def main() -> None:
    try:
        import pandas  # noqa: F401
    except ImportError:
        sys.exit("pandas가 없습니다. 가상환경을 켜고 실행해 주세요: source .venv/bin/activate")

    steps = sys.argv[1:] or DEFAULT
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        sys.exit(f"모르는 단계: {unknown}. 가능한 단계: {list(STEPS)}")

    # 노트북 커널은 PATH에서 'python'을 찾는다 → 가상환경 폴더를 맨 앞에 둬야 같은 파이썬으로 실행됨
    env = dict(os.environ, PATH=str(Path(PY).parent) + os.pathsep + os.environ.get("PATH", ""))

    for name in steps:
        print(f"\n===== {name} =====", flush=True)
        result = subprocess.run(STEPS[name], cwd=ROOT, env=env)
        if result.returncode != 0:
            sys.exit(f"\n'{name}' 단계에서 멈췄습니다 (위 메시지 확인). 뒤 단계는 실행하지 않았습니다.")

    print("\n전체 완료")


if __name__ == "__main__":
    main()
