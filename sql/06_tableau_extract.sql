-- 질문: 태블로에서 회차·기간·편입 연도로 자유롭게 걸러 보려면 어떤 표가 필요한가?
-- 뽑는 것: 2015년 이후 회차 × 월 1행 (MBS, 잔액 > 0). 금액은 억 원, 비율은 %
-- 태블로에서는 연체율을 다시 '잔액 가중'으로 계산해야 한다:
--   계산된 필드  [연체율] = SUM([Delinq Balance Eok]) / SUM([Loan Balance Eok]) * 100
--   (Delinq Rate 필드를 AVG로 쓰면 '평균의 평균' 함정 — 노트북 01의 5절)

SELECT
    series,
    issue_year,
    base_month,
    age_m,
    ROUND(loan_balance   / 100000.0, 2)                               AS loan_balance_eok,
    ROUND(delinq_balance / 100000.0, 3)                               AS delinq_balance_eok,
    ROUND(delinq_rate, 4)                                             AS delinq_rate,
    loan_balance >= 10000000                                          AS is_100eok_plus,   -- 1/0
    CASE WHEN loan_balance >= 10000000
         THEN ROUND(PERCENT_RANK() OVER (
                  PARTITION BY base_month, loan_balance >= 10000000 ORDER BY delinq_rate) * 100, 1)
    END                                                               AS rate_rank_pct      -- 100억 이상 회차 안에서의 순위
FROM pool_monthly
WHERE base_month >= '2015-01-01'
ORDER BY base_month, series;
