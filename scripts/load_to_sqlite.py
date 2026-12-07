"""원본 CSV를 SQLite에 넣고 분석용 테이블 두 개를 만든다.

    python scripts/load_to_sqlite.py

만드는 테이블 (data/hf_mbs.sqlite — VS Code의 SQLite 확장으로 열어 볼 수 있음)
- raw_delinquency : 원본 그대로 (회차 x 기준월)
- pool            : 회차(대출 묶음) 마스터 — 회차당 1행
- pool_monthly    : 분석용 월별 테이블 — 회차 x 기준월 1행, 연체율을 잔액으로 다시 계산

정제 기준 (README '데이터' 절에도 적어 둠)
1. MBS만 사용. MBB(커버드본드), SLBS(학자금)는 성격이 달라 제외
2. 대출잔액이 0인 달은 제외 (상환이 끝난 회차)
3. 연체율은 공시값 대신 '연체대출잔액 / 기준월 대출잔액'으로 다시 계산
   → 2013년 2월 등 공시 연체율이 잔액과 맞지 않는 달이 있어서 (sql/00_data_check.sql 참고)

SQLite 메모
- 날짜 자료형이 없어서 기준일은 'YYYY-MM-DD' 글자로 저장한다. 이 형식이면 글자 비교(<, BETWEEN)가 날짜 순서와 같다.
- 개월 수 계산 함수가 없어서 month_idx(= 연도*12 + 월)라는 정수 열을 만들어 둔다.
  두 달의 month_idx 차이가 곧 개월 수다 (편입 후 개월, n개월 전·후 찾기에 사용).
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "raw" / "hf_mbs_delinquency.csv"
DB = ROOT / "data" / "hf_mbs.sqlite"

# 원자료 테이블 — 자료형을 직접 정해 둔다 (금액은 천원 단위 정수)
CREATE_RAW = """
CREATE TABLE raw_delinquency (
    series            TEXT    NOT NULL,   -- 회차 이름 예) 'MBS 2004-07'
    base_date         TEXT    NOT NULL,   -- 기준일(월말) 'YYYY-MM-DD'
    overdue_principal INTEGER,            -- 연체 원금(천원)
    overdue_interest  INTEGER,            -- 연체 이자(천원)
    overdue_total     INTEGER,            -- 연체원리금(천원)
    delinq_rate2      REAL,               -- 공시 연체율(%) — 잔액 기준
    delinq_balance    INTEGER,            -- 1개월 이상 연체대출잔액(천원)
    loan_balance      INTEGER,            -- 기준월 대출잔액(천원)
    delinq_rate1      REAL                -- 공시 연체율(%) — 원리금 기준
)
"""

# 회차 마스터: 이름에서 상품 종류와 발행연도를 떼어 내고, 처음 잡힌 달을 '편입월'로 본다
CREATE_POOL = """
CREATE TABLE pool AS
WITH first AS (
    SELECT series, MIN(base_date) AS first_month
    FROM raw_delinquency
    WHERE loan_balance > 0
    GROUP BY series
)
SELECT
    f.series,
    substr(f.series, 1, instr(f.series, ' ') - 1)                        AS bond_type,   -- 'MBS'
    CAST(substr(f.series, instr(f.series, ' ') + 1, 4) AS INTEGER)       AS issue_year,  -- 2004
    f.first_month,
    CAST(strftime('%Y', f.first_month) AS INTEGER) * 12
      + CAST(strftime('%m', f.first_month) AS INTEGER)                   AS first_idx,
    r.loan_balance                                                       AS first_balance -- 편입월 잔액
FROM first f
JOIN raw_delinquency r
  ON r.series = f.series AND r.base_date = f.first_month
"""

CREATE_POOL_MONTHLY = """
CREATE TABLE pool_monthly AS
WITH m AS (
    SELECT
        r.*,
        CAST(strftime('%Y', r.base_date) AS INTEGER) * 12
          + CAST(strftime('%m', r.base_date) AS INTEGER) AS month_idx
    FROM raw_delinquency r
)
SELECT
    m.series,
    p.issue_year,
    m.base_date                                   AS base_month,
    m.month_idx,                                                      -- 연도*12+월 (개월 계산용)
    m.month_idx - p.first_idx                     AS age_m,           -- 편입 후 경과 개월
    m.loan_balance,                                                   -- 기준월 대출잔액(천원)
    m.delinq_balance,                                                 -- 1개월 이상 연체대출잔액(천원)
    m.overdue_total,                                                  -- 연체원리금(천원)
    m.delinq_balance * 100.0 / m.loan_balance     AS delinq_rate,     -- 연체율(%)
    m.delinq_rate2                                AS published_rate   -- 공시 연체율(%), 비교용
FROM m
JOIN pool p ON p.series = m.series
WHERE p.bond_type = 'MBS'
  AND m.loan_balance > 0
"""


def main() -> None:
    if not CSV.exists():
        raise SystemExit(f"{CSV} 가 없습니다. 먼저 scripts/fetch_hf_data.py 로 받아 주세요.")

    DB.unlink(missing_ok=True)          # 매번 새로 만든다 (원자료가 바뀌어도 결과가 꼬이지 않게)
    con = sqlite3.connect(DB)

    con.execute(CREATE_RAW)
    raw = pd.read_csv(CSV, dtype={"series": str, "base_date": str})
    raw.to_sql("raw_delinquency", con, if_exists="append", index=False)

    con.execute(CREATE_POOL)
    con.execute(CREATE_POOL_MONTHLY)

    # 자주 거는 조건(회차, 기준월)에 색인을 만들어 둔다 — 05번 SQL처럼 같은 표를 여러 번 붙일 때 빨라진다
    con.execute("CREATE UNIQUE INDEX ix_pm_series_month ON pool_monthly (series, month_idx)")
    con.execute("CREATE INDEX ix_pm_month ON pool_monthly (base_month)")
    con.commit()

    for t in ("raw_delinquency", "pool", "pool_monthly"):
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"{t:<16} {n:>8,} 행")
    con.close()
    print(f"\n완료 → {DB}")


if __name__ == "__main__":
    main()
