-- 질문: 어떤 기준으로 미리 골라야 6개월 뒤 '연체율 상위 10%'가 될 회차를 잘 잡는가?
-- 뽑는 것: 후보 기준 1개당 1행 — 걸린 수, 적중률(precision), 놓치지 않은 비율(recall), 무작위 대비 배수(lift)
-- 방법: 2019.01~2026.04 매달, '아직 상위 10%가 아닌' 회차를 대상으로 기준을 적용하고 6개월 뒤 실제 순위와 비교
-- 결과: '3개월 연속 상승'은 lift 1.2배로 약함. '현재 상위 25%'는 lift 4.6배, 6개월 뒤 상위 10% 신규 진입의 80%를 미리 잡음 (적중률 14.7%)
-- 수정: 처음에는 LAG/LEAD(행 순서)로 n개월 전·후 값을 붙였으나, 잔액 100억 원 미만 달이 빠진 회차에서는 정확히 n개월이 아니게 됨
--       → 05번처럼 월 번호(month_idx) 조인으로 바꿈. 어긋나던 행(36행)은 모두 검증 기간 밖이라 결과 숫자는 같음

WITH target AS (   -- 대출잔액 100억 원 이상 회차만
    SELECT * FROM pool_monthly WHERE loan_balance >= 10000000
),
month_median AS (   -- 달마다 연체율 중앙값. SQLite에는 MEDIAN 함수가 없어 순번으로 가운데 값을 찾는다
    SELECT base_month, AVG(delinq_rate) AS month_median
    FROM (
        SELECT
            base_month,
            delinq_rate,
            ROW_NUMBER() OVER (PARTITION BY base_month ORDER BY delinq_rate) AS rn,   -- 작은 순서 번호
            COUNT(*)     OVER (PARTITION BY base_month)                      AS cnt   -- 그달 회차 수
        FROM target
        WHERE delinq_rate IS NOT NULL
    )
    WHERE rn IN ((cnt + 1) / 2, (cnt + 2) / 2)   -- 홀수면 가운데 1개, 짝수면 가운데 2개 (정수 나눗셈)
    GROUP BY base_month
),
ranked AS (
    SELECT
        t.*,
        PERCENT_RANK() OVER (PARTITION BY t.base_month ORDER BY t.delinq_rate) AS pct_rank,
        md.month_median
    FROM target t
    LEFT JOIN month_median md ON md.base_month = t.base_month
),
feat AS (   -- 과거·미래 값은 행 순서(LAG/LEAD)가 아니라 월 번호로 붙인다.
            -- 잔액 100억 원 미만인 달이 빠진 회차는 행 순서로 붙이면 7개월 뒤 값을 '6개월 뒤'로 가져온다 (05번과 같은 방식)
    SELECT
        b.*,
        l1.delinq_rate AS r1,
        l2.delinq_rate AS r2,
        l3.delinq_rate AS r3,
        l6.delinq_rate AS r6,
        f6.pct_rank    AS pct_rank_6m_later
    FROM ranked b
    LEFT JOIN ranked l1 ON l1.series = b.series AND l1.month_idx = b.month_idx - 1
    LEFT JOIN ranked l2 ON l2.series = b.series AND l2.month_idx = b.month_idx - 2
    LEFT JOIN ranked l3 ON l3.series = b.series AND l3.month_idx = b.month_idx - 3
    LEFT JOIN ranked l6 ON l6.series = b.series AND l6.month_idx = b.month_idx - 6
    LEFT JOIN ranked f6 ON f6.series = b.series AND f6.month_idx = b.month_idx + 6   -- 정확히 6개월 뒤
),
sample AS (
    SELECT
        *,
        CASE WHEN pct_rank_6m_later >= 0.90 THEN 1 ELSE 0 END      AS became_top10,   -- 정답(1/0)
        (delinq_rate > r1 AND r1 > r2 AND r2 > r3)                  AS rising_3m
    FROM feat
    WHERE base_month BETWEEN '2019-01-31' AND '2026-04-30'   -- 날짜는 'YYYY-MM-DD' 글자라 글자 비교 = 날짜 비교
      AND age_m >= 6
      AND r6 IS NOT NULL
      AND pct_rank_6m_later IS NOT NULL
      AND pct_rank < 0.90                                         -- 이미 상위 10%인 회차는 제외 (새로 들어오는 회차를 잡는 게 목적)
),
rules AS (
    SELECT '① 3개월 연속 상승'                 AS rule, rising_3m                                  AS flag, became_top10 FROM sample
    UNION ALL SELECT '② 3개월 연속 상승 + 중앙값 초과', rising_3m AND delinq_rate > month_median, became_top10 FROM sample
    UNION ALL SELECT '③ 6개월 전 대비 2배 + 중앙값 초과', delinq_rate >= 2 * r6 AND delinq_rate > month_median, became_top10 FROM sample
    UNION ALL SELECT '④ 현재 상위 50%',                pct_rank >= 0.50, became_top10 FROM sample
    UNION ALL SELECT '⑤ 현재 상위 25%',                pct_rank >= 0.75, became_top10 FROM sample
    UNION ALL SELECT '⑥ 현재 상위 25% + 3개월 연속 상승', pct_rank >= 0.75 AND rising_3m, became_top10 FROM sample
)
SELECT
    rule,
    SUM(CASE WHEN flag THEN 1 ELSE 0 END)                                     AS flagged,         -- 경보 수
    ROUND(AVG(CASE WHEN flag THEN became_top10 END) * 100, 1)                 AS precision_pct,   -- 경보 중 실제로 된 비율
    ROUND(SUM(CASE WHEN flag THEN became_top10 ELSE 0 END) * 100.0
          / SUM(became_top10), 1)                                             AS recall_pct,      -- 실제 된 회차 중 미리 잡은 비율
    ROUND(AVG(CASE WHEN flag THEN became_top10 END) / AVG(became_top10), 1)   AS lift,            -- 무작위로 고를 때 대비 몇 배
    ROUND(AVG(became_top10) * 100, 1)                                         AS base_rate_pct
FROM rules
GROUP BY rule
ORDER BY rule;
