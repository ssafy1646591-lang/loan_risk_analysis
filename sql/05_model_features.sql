-- 질문: 규칙(상위 25%) 대신 여러 신호를 함께 보는 모델이 6개월 뒤 위험 회차를 더 잘 고르는가? — 모델 학습용 표
-- 뽑는 것: 회차 × 기준월 1행. 그달 기준으로 알 수 있는 값(특성)과 6개월 뒤 결과(정답)
-- 04번과 다른 점
--   1) 과거·미래 값을 LAG/LEAD(행 순서) 대신 '월 번호(month_idx = 연도*12+월)'로 붙임 → 중간에 빠진 달이 있어도 정확히 n개월 전/후를 가져옴
--      (빠진 달이 3곳 있음. 행 순서로 붙이면 그 회차는 7개월 뒤 값을 6개월 뒤로 착각함)
--   2) 연체원리금 비율, 잔존 비율 등 특성을 더 만듦
-- 대상: 대출잔액 100억 원 이상 회차 (04번과 같음). 노트북 03에서 사용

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
base AS (
    SELECT
        m.series,
        m.issue_year,
        m.base_month,
        m.month_idx,
        m.age_m,
        m.loan_balance,
        m.delinq_balance,
        m.overdue_total,
        m.delinq_rate,
        p.first_balance,
        PERCENT_RANK() OVER (PARTITION BY m.base_month ORDER BY m.delinq_rate) AS pct_rank,
        md.month_median
    FROM target m
    JOIN pool p         ON p.series = m.series
    LEFT JOIN month_median md ON md.base_month = m.base_month
)
SELECT
    b.series,
    b.issue_year,
    b.base_month,
    b.age_m,
    b.loan_balance,
    b.delinq_balance,
    b.delinq_rate,
    b.pct_rank,
    b.month_median,
    b.loan_balance * 1.0 / b.first_balance          AS remaining_ratio,    -- 처음 대비 남은 잔액 비율 (상환 속도)
    b.overdue_total * 100.0 / b.loan_balance        AS overdue_amt_rate,   -- 밀린 원리금 / 잔액 (%) — 연체잔액보다 먼저 움직이는지 확인용
    l1.delinq_rate                                  AS rate_1m_ago,
    l2.delinq_rate                                  AS rate_2m_ago,
    l3.delinq_rate                                  AS rate_3m_ago,
    l6.delinq_rate                                  AS rate_6m_ago,
    f6.pct_rank                                     AS pct_rank_6m_later   -- 정답 계산용 (특성으로 쓰면 안 됨)
FROM base b
LEFT JOIN base l1 ON l1.series = b.series AND l1.month_idx = b.month_idx - 1   -- 1개월 전
LEFT JOIN base l2 ON l2.series = b.series AND l2.month_idx = b.month_idx - 2
LEFT JOIN base l3 ON l3.series = b.series AND l3.month_idx = b.month_idx - 3
LEFT JOIN base l6 ON l6.series = b.series AND l6.month_idx = b.month_idx - 6
LEFT JOIN base f6 ON f6.series = b.series AND f6.month_idx = b.month_idx + 6   -- 6개월 뒤 (정답)
ORDER BY b.base_month, b.series;
