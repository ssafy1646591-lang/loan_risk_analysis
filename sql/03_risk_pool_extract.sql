-- 질문: 이번 달 집중 관리할 '부실 위험 회차'는 어디인가?
-- 뽑는 것: 최신 기준월의 대출잔액 100억 원 이상 회차 전부 — 회차 1개당 1행, 관리 구분 포함 (태블로 산점도용)
-- 관리 구분 (2축)
--   비율 축: 그달 연체율 순위 상위 25%       → 위험'도'가 높은 회차
--   금액 축: 그달 연체대출잔액 순위 상위 25% → 손실 '규모'가 큰 회차
--   둘 다 해당 = 집중 관리 / 하나만 = 비율 위험·금액 위험 / 둘 다 아님 = 일반
-- 결과 (2026년 10월, 371개 회차)
--   연체율 상위 25%(93개)만 보면 전체 연체잔액의 21%밖에 안 잡힘 — 대부분 오래되고 작은 회차
--   연체금액 상위 25%(93개)가 연체잔액의 51.5%를 차지 — 주로 2019~2024년에 편입된 큰 회차
--   두 기준을 합치면 163개 회차로 연체잔액의 61.3%를 관리 대상에 넣을 수 있음. 겹치는 회차는 23개뿐
-- 메모: 작은 회차는 몇 건만 밀려도 연체율이 튀어서 100억 원 미만은 제외

WITH latest AS (
    SELECT
        p.*,
        PERCENT_RANK() OVER (ORDER BY delinq_rate)    AS rate_rank,
        PERCENT_RANK() OVER (ORDER BY delinq_balance) AS amount_rank,
        SUM(delinq_balance) OVER ()                   AS total_delinq
    FROM pool_monthly p
    WHERE base_month = (SELECT MAX(base_month) FROM pool_monthly)
      AND loan_balance >= 10000000                    -- 단위 천원 → 100억 원
),
trend AS (   -- 최근 추세: 3개월 연속 상승 여부, 6개월 전 대비 변화
    SELECT
        series,
        base_month,
        delinq_rate > LAG(delinq_rate, 1) OVER w
          AND LAG(delinq_rate, 1) OVER w > LAG(delinq_rate, 2) OVER w
          AND LAG(delinq_rate, 2) OVER w > LAG(delinq_rate, 3) OVER w AS rising_3m,
        delinq_rate - LAG(delinq_rate, 6) OVER w                    AS change_6m
    FROM pool_monthly
    WINDOW w AS (PARTITION BY series ORDER BY base_month)
)
SELECT
    l.series,
    l.issue_year,
    l.base_month,
    l.age_m,
    ROUND(l.loan_balance   / 100000.0, 1)                  AS loan_balance_eok,     -- 억 원
    ROUND(l.delinq_balance / 100000.0, 2)                  AS delinq_balance_eok,
    ROUND(l.delinq_rate, 3)                                AS delinq_rate,
    ROUND(t.change_6m, 3)                                  AS change_6m_pctp,
    COALESCE(t.rising_3m, FALSE)                           AS rising_3m,
    ROUND(l.rate_rank * 100, 1)                            AS rate_rank_pct,
    ROUND(l.amount_rank * 100, 1)                          AS amount_rank_pct,
    CASE
        WHEN l.rate_rank >= 0.75 AND l.amount_rank >= 0.75 THEN '집중 관리'
        WHEN l.rate_rank >= 0.75                           THEN '비율 위험'
        WHEN l.amount_rank >= 0.75                         THEN '금액 위험'
        ELSE '일반'
    END                                                    AS watch_group,
    ROUND(l.delinq_balance * 100.0 / l.total_delinq, 2)    AS share_of_delinq_pct
FROM latest l
LEFT JOIN trend t USING (series, base_month)
ORDER BY l.delinq_balance DESC;
