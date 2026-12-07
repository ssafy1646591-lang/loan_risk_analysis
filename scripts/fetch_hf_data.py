"""한국주택금융공사 K-MBS '기초자산 연체율'을 연도별로 받아 CSV 하나로 저장한다.

    python scripts/fetch_hf_data.py

출처: https://kmbs.hf.go.kr  통계자료 > 기초자산 연체율 (공공데이터포털 15102690 과 같은 통계)
화면에서 조회 버튼을 누를 때 호출되는 주소를 그대로 사용한다. 한 번에 1년씩, 사이사이 쉬면서 받는다.

컬럼 (단위: 금액 천원, 비율 %)
- series             발행회차 (예: MBS 2018-18)
- base_date          기준월 말일
- overdue_principal  연체원금
- overdue_interest   연체이자
- overdue_total      연체원리금 합계 (1일 이상)
- delinq_rate2       연체율2 = 연체대출잔액 / 기준월 대출잔액
- delinq_balance     연체대출잔액 (2007년 이후: 1개월 이상 연체대출잔액)
- loan_balance       기준월 대출잔액
- delinq_rate1       연체율1 = 연체원리금 / 대출잔액 (2019년 2월부터 산정 중단)
"""
import csv
import time
from datetime import date
from pathlib import Path

import requests

URL = "https://kmbs.hf.go.kr/biz/IssueDetl/getBAdelayRatData.do"
OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "hf_mbs_delinquency.csv"

FIELDS = {  # 응답 키 → 저장할 컬럼명
    "LIQD_PLAN_CD": "series", "DATA_DATE": "base_date",
    "Y_BMONEY": "overdue_principal", "Y_IMONEY": "overdue_interest", "Y_SMONEY": "overdue_total",
    "A_RATE2": "delinq_rate2", "A_SANG": "delinq_balance", "Y_REMAINDER": "loan_balance",
    "Y_RRATE": "delinq_rate1",
}


def fetch_year(session: requests.Session, year: int) -> list[dict]:
    form = {
        "checkBoxVal": "dividnd", "TAB_ID": "SM4000", "SUB_TAB_ID": "subtab_1", "totFlag": "N",
        "bondCls": "MBS", "bondClsDtl": "", "issueYr": "", "liqdPlanCd": "", "trnchCd": "",
        "startDt": f"{year}-01-01", "endDt": f"{year}-12-31",
    }
    res = session.post(URL, data=form, headers={"X-Requested-With": "XMLHttpRequest"}, timeout=60)
    res.raise_for_status()
    return res.json().get("list", [])


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    rows = []
    for year in range(2004, date.today().year + 1):
        part = fetch_year(session, year)
        rows += [{new: r.get(old) for old, new in FIELDS.items()} for r in part]
        print(f"{year}: {len(part):,}행")
        time.sleep(1)

    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(FIELDS.values()))
        w.writeheader()
        w.writerows(rows)
    print(f"\n총 {len(rows):,}행 → {OUT}")


if __name__ == "__main__":
    main()
