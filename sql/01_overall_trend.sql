-- 질문: 전체 연체율은 언제부터, 얼마나 올랐나?
-- 뽑는 것: 기준월 1개당 1행 — 전체 대출잔액, 연체대출잔액, 연체율, 집계된 회차 수
-- 결과: 2022년 3월 0.172%로 바닥 → 2026년 10월 0.558% (3.2배)
-- 메모: 회차별 연체율을 단순 평균하면 작은 회차의 영향이 커지므로, 잔액 합계끼리 나눈 '가중 연체율'을 쓴다

SELECT
    base_month,
    COUNT(*)                                       AS pools,
    SUM(loan_balance)                              AS loan_balance,
    SUM(delinq_balance)                            AS delinq_balance,
    SUM(delinq_balance) * 100.0 / SUM(loan_balance) AS delinq_rate
FROM pool_monthly
WHERE delinq_balance IS NOT NULL   -- 2007년 8월까지는 연체잔액이 비어 있음(공사 원자료). 빈 달은 연체율을 낼 수 없어 제외
GROUP BY base_month
ORDER BY base_month;
