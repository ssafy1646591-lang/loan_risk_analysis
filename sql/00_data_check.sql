-- 질문: 분석 전에 데이터를 믿어도 되는가?
-- 뽑는 것: 행 수, 중복, 빈 값, 공시 연체율과 잔액으로 계산한 연체율이 다른 달
-- 결과: 중복 0건. 공시 연체율이 잔액과 0.01%p 넘게 다른 행 151건(대부분 2013년 2월) → 연체율은 잔액으로 다시 계산해서 사용

-- 1) 기본 현황
SELECT
    COUNT(*)                                                AS rows,
    COUNT(DISTINCT series)                                  AS pools,
    MIN(base_date)                                          AS first_month,
    MAX(base_date)                                          AS last_month,
    SUM(CASE WHEN loan_balance = 0 THEN 1 ELSE 0 END)       AS zero_balance_rows,   -- 조건부 개수는 SUM(CASE WHEN ...)
    SUM(CASE WHEN delinq_rate2 IS NULL THEN 1 ELSE 0 END)   AS null_rate_rows
FROM raw_delinquency;

-- 2) 회차 x 기준월 중복 (0이어야 정상)
SELECT COUNT(*) AS duplicated_keys
FROM (
    SELECT series, base_date
    FROM raw_delinquency
    GROUP BY series, base_date
    HAVING COUNT(*) > 1
);

-- 3) 공시 연체율 vs 계산 연체율 — 어느 달에 어긋나는가
SELECT
    substr(base_date, 1, 7)                                             AS month,
    COUNT(*)                                                            AS mismatched_rows,
    ROUND(AVG(delinq_rate2 - delinq_balance * 100.0 / loan_balance), 3) AS avg_gap_pctp
FROM raw_delinquency
WHERE loan_balance > 0
  AND delinq_rate2 IS NOT NULL
  AND ABS(delinq_rate2 - delinq_balance * 100.0 / loan_balance) > 0.01
GROUP BY month
ORDER BY mismatched_rows DESC;
