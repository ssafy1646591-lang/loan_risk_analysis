"""스크립트·노트북이 같이 쓰는 설정.

경로와 SQL 실행 방법을 한곳에 모아 두면, 노트북과 스크립트가 같은 숫자를 내는지 걱정할 필요가 없다.
"""
from pathlib import Path

import sqlite3

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "hf_mbs.sqlite"
SQL = ROOT / "sql"
OUT = ROOT / "data" / "processed"
FIG = ROOT / "docs" / "figures"

# 관리 구분 색: 위험할수록 진한 붉은색, 일반은 회색
GROUP_COLOR = {"집중 관리": "#c0392b", "금액 위험": "#e67e22", "비율 위험": "#2980b9", "일반": "#bdc3c7"}

# 단위: 원자료 금액은 천원. 100억 원 = 10,000,000 천원
MIN_BALANCE = 10_000_000

# SQLite에는 날짜·참거짓 자료형이 없다 → 날짜는 'YYYY-MM-DD' 글자, 참거짓은 0/1로 저장된다.
# 파이썬으로 가져올 때 원래 자료형으로 바꿔 준다 (그래프 x축, 표 표시용).
DATE_COLS = {"base_date", "base_month", "first_month", "last_month"}
BOOL_COLS = {"rising_3m", "is_100eok_plus"}


def connect() -> sqlite3.Connection:
    """분석용 DB를 읽기 전용으로 연다 (실수로 원본 테이블을 바꾸지 않도록)."""
    if not DB.exists():
        raise SystemExit(f"{DB} 가 없습니다. 먼저 python run_all.py data 를 실행해 주세요.")
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def query(con, sql: str) -> pd.DataFrame:
    """SQL 한 개를 실행해 DataFrame으로 돌려준다. 날짜·참거짓 열은 자료형을 되살린다."""
    df = pd.read_sql_query(sql, con)
    for col in df.columns:
        if col in DATE_COLS:
            df[col] = pd.to_datetime(df[col])
        elif col in BOOL_COLS:
            df[col] = df[col].astype(bool)
    return df


def split_queries(text: str) -> list[str]:
    """SQL 파일을 ';' 기준으로 나누고 주석만 있는 조각은 버린다."""
    return [q for q in text.split(";")
            if any(l.strip() and not l.strip().startswith("--") for l in q.splitlines())]


def run_sql(con, name: str, verbose: bool = False) -> pd.DataFrame:
    """sql/ 폴더의 파일을 실행하고 마지막 쿼리 결과를 돌려준다."""
    queries = split_queries((SQL / name).read_text(encoding="utf-8"))
    result = None
    for q in queries:
        result = query(con, q)
        if verbose and len(queries) > 1:
            print(result.to_string(index=False), "\n")
    return result


def run_sql_all(con, name: str) -> list[pd.DataFrame]:
    """여러 쿼리가 든 SQL 파일(00번 등)의 결과를 모두 돌려준다."""
    queries = split_queries((SQL / name).read_text(encoding="utf-8"))
    return [query(con, q) for q in queries]


def set_plot_style() -> None:
    """한글 글꼴과 공통 스타일. 맥은 AppleGothic, 윈도우는 'Malgun Gothic'으로 바꾸면 된다."""
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False
    plt.rcParams["figure.dpi"] = 110
