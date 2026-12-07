-- 질문: 이번에 받은 데이터로 분석을 돌려도 되는가? (매월 분석 전에 실행)
-- 뽑는 것: 점검 1개당 1행 — 점검 이름, 기대값, 실제값, 통과 여부
-- 원칙
--   - '없어야 하는 것'은 기대값 0 (중복, 음수, 말이 안 되는 값)
--   - '이미 알고 있는 문제'는 그 건수를 기대값으로 고정 (공시값 오류 151건 등)
--     → 건수가 바뀌면 새 자료에 새로운 문제가 생겼다는 신호
-- 실행: python scripts/check_quality.py  (하나라도 실패하면 멈춤. python run_all.py 에도 포함)

WITH checks AS (

    -- ── 원자료 ──────────────────────────────────────────
    SELECT 1 AS no, '원자료' AS area, '회차 × 기준월 중복' AS check_name, 0 AS expected,
           (SELECT COUNT(*) FROM (SELECT series, base_date FROM raw_delinquency
                                  GROUP BY 1, 2 HAVING COUNT(*) > 1)) AS actual,
           '중복이 있으면 잔액이 두 번 더해진다' AS why

    UNION ALL
    SELECT 2, '원자료', '음수 잔액', 0,
           (SELECT COUNT(*) FROM raw_delinquency WHERE loan_balance < 0 OR delinq_balance < 0),
           '잔액은 음수일 수 없다'

    UNION ALL
    SELECT 3, '원자료', '연체잔액 > 대출잔액', 0,
           (SELECT COUNT(*) FROM raw_delinquency WHERE delinq_balance > loan_balance),
           '연체잔액은 대출잔액의 일부여야 한다'

    UNION ALL
    SELECT 4, '원자료', '월말이 아닌 기준일', 0,
           (SELECT COUNT(*) FROM raw_delinquency WHERE base_date <> date(base_date, 'start of month', '+1 month', '-1 day')),   -- 그달 말일과 같은지
           '기준일이 월말이어야 월 번호(month_idx)와 1:1로 맞는다'

    UNION ALL
    SELECT 5, '원자료', '공시 연체율 불일치 (알려진 문제)', 151,
           (SELECT COUNT(*) FROM raw_delinquency
            WHERE loan_balance > 0 AND delinq_rate2 IS NOT NULL
              AND ABS(delinq_rate2 - delinq_balance * 100.0 / loan_balance) > 0.01),
           '늘어나면 새 자료의 공시값에 문제가 생긴 것 → 잔액 재계산 기준 재확인'

    UNION ALL
    SELECT 6, '원자료', '그중 2013년 2월 건수 (알려진 문제)', 139,
           (SELECT COUNT(*) FROM raw_delinquency
            WHERE substr(base_date, 1, 7) = '2013-02'
              AND loan_balance > 0 AND delinq_rate2 IS NOT NULL
              AND ABS(delinq_rate2 - delinq_balance * 100.0 / loan_balance) > 0.01),
           '불일치가 한 달에 몰린 것이 공시 처리 문제라는 판단의 근거'

    UNION ALL
    SELECT 7, '원자료', 'MBS 2019.03 이후 연체원리금 최댓값 (알려진 문제)', 0,
           (SELECT MAX(overdue_total) FROM raw_delinquency
            WHERE series LIKE 'MBS %' AND base_date >= '2019-03-01'),
           'MBS는 2019년 2월부터 0이라 모델에서 뺐다(학자금 SLBS에는 값이 있음). 0이 아니게 되면 공사가 값을 다시 채운 것'

    -- ── 분석용 테이블 ─────────────────────────────────────
    UNION ALL
    SELECT 8, '분석용', 'MBS가 아닌 회차', 0,
           (SELECT COUNT(*) FROM pool_monthly WHERE series NOT LIKE 'MBS %'),
           '정제 기준: MBS만 사용'

    UNION ALL
    SELECT 9, '분석용', '대출잔액 0 이하인 행', 0,
           (SELECT COUNT(*) FROM pool_monthly WHERE loan_balance <= 0),
           '정제 기준: 상환이 끝난 달 제외 (0으로 나누기 방지)'

    UNION ALL
    SELECT 10, '분석용', '연체율 0~100% 밖', 0,
           (SELECT COUNT(*) FROM pool_monthly WHERE delinq_rate < 0 OR delinq_rate > 100),
           '다시 계산한 연체율이 말이 되는 범위인지'

    UNION ALL
    SELECT 11, '분석용', '편입 후 개월이 음수인 행', 0,
           (SELECT COUNT(*) FROM pool_monthly WHERE age_m < 0),
           '편입월 추정(처음 잡힌 달)이 맞게 들어갔는지'

    UNION ALL
    SELECT 12, '분석용', '회차 안에서 빠진 달 (알려진 문제)', 3,
           (SELECT COUNT(*) FROM (
                SELECT month_idx - LAG(month_idx) OVER (PARTITION BY series ORDER BY month_idx) AS gap
                FROM pool_monthly) WHERE gap > 1),
           '04번의 LAG/LEAD(행 순서)는 빠진 달에서 어긋난다 → 05번은 월 번호로 붙임'
)
SELECT
    no,
    area,
    check_name,
    expected,
    actual,
    CASE WHEN actual = expected THEN '통과' ELSE '실패' END AS result,
    why
FROM checks
ORDER BY no;
