"""데이터 품질 점검 — 분석 전에 sql/07_quality_checks.sql 을 실행하고, 하나라도 실패하면 멈춘다.

    python scripts/check_quality.py

결과는 data/processed/00_quality_checks.csv 에도 저장한다 (태블로·포트폴리오용 점검표).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from loanrisk.common import OUT, connect, run_sql  # noqa: E402


def main() -> None:
    con = connect()
    result = run_sql(con, "07_quality_checks.sql")
    con.close()

    OUT.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT / "00_quality_checks.csv", index=False, encoding="utf-8-sig")

    print(result[["no", "check_name", "expected", "actual", "result"]].to_string(index=False))

    failed = result[result.result == "실패"]
    if len(failed):
        print(f"\n점검 {len(failed)}개 실패 — 분석을 멈춥니다. 'why' 열을 보고 원자료를 확인하세요.")
        sys.exit(1)
    print(f"\n점검 {len(result)}개 모두 통과")


if __name__ == "__main__":
    main()
