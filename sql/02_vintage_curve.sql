-- 질문: 최근에 나간 대출일수록 연체가 빨리 쌓이는가? (빈티지 분석)
-- 뽑는 것: 발행연도 x 편입 후 경과 개월 1개당 1행 — 그 시점의 가중 연체율
-- 결과: 편입 12개월 시점 연체율 2020~2021년 발행분 0.07%대 → 2023년 0.24%, 2024년 0.34% (약 4~5배)
-- 메모: 같은 '나이'끼리 비교해야 공정하다. 오래된 회차는 원래 연체가 쌓여 있으므로 기준월로만 비교하면 착시가 생긴다

SELECT
    issue_year,
    age_m,
    COUNT(*)                                        AS pools,
    SUM(delinq_balance) * 100.0 / SUM(loan_balance) AS delinq_rate
FROM pool_monthly
WHERE issue_year >= 2015
  AND age_m <= 60
GROUP BY issue_year, age_m
HAVING COUNT(*) >= 3          -- 회차가 너무 적은 칸은 흔들림이 커서 제외
ORDER BY issue_year, age_m;
