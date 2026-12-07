"""sql/ 의 쿼리를 차례로 실행해서 결과 CSV(태블로용)와 그래프를 만든다.

    python scripts/run_analysis.py

결과물
- data/processed/*.csv   태블로에서 바로 불러 쓰는 표
- docs/figures/*.png     README·포트폴리오에 넣는 그래프
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from loanrisk.common import FIG, GROUP_COLOR, OUT, connect, run_sql, set_plot_style  # noqa: E402

set_plot_style()


def run(con, name: str) -> pd.DataFrame:
    return run_sql(con, name, verbose=True)


def fig_trend(df: pd.DataFrame) -> None:
    d = df[df.base_month >= "2007-01-01"]
    low = d[d.base_month >= "2019-01-01"].nsmallest(1, "delinq_rate").iloc[0]
    last = d.iloc[-1]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(d.base_month, d.delinq_rate, color="#34495e", lw=2)
    ax.set_ylim(-0.08, 1.15)
    for row, label, dy in [(low, "바닥", -0.25), (last, "최근", 0.2)]:
        ax.scatter(row.base_month, row.delinq_rate, color="#c0392b", zorder=3)
        ax.annotate(f"{label} {row.base_month:%Y.%m}\n{row.delinq_rate:.3f}%", (row.base_month, row.delinq_rate),
                    xytext=(0, 40 if dy > 0 else -38), textcoords="offset points", ha="center", fontsize=10)
    ax.set_title(f"주택담보대출 MBS 기초자산 연체율: {low.base_month:%Y.%m} 이후 {last.delinq_rate / low.delinq_rate:.1f}배",
                 loc="left", fontsize=13)
    ax.set_ylabel("연체율 (%)  = 1개월 이상 연체잔액 / 대출잔액")
    fig.tight_layout()
    fig.savefig(FIG / "01_overall_trend.png", dpi=150)
    plt.close(fig)


def fig_vintage(df: pd.DataFrame) -> None:
    d = df[(df.issue_year >= 2019) & (df.age_m <= 48)]
    fig, ax = plt.subplots(figsize=(10, 5))
    # 2022년까지는 파란 계열(금리 인상 전후), 2023년부터는 붉은 계열로 구분
    palette = {2019: "#9ecae1", 2020: "#6baed6", 2021: "#3182bd", 2022: "#08519c",
               2023: "#fdae6b", 2024: "#f16913", 2025: "#d94801", 2026: "#7f2704"}
    for y, g in d.groupby("issue_year"):
        ax.plot(g.age_m, g.delinq_rate, label=f"{y}년", color=palette.get(y, "#999"), lw=2.2 if y >= 2023 else 1.6)
    ax.axvline(12, color="#999", ls=":", lw=1)
    ax.text(12.5, ax.get_ylim()[1] * 0.92, "편입 12개월", color="#777", fontsize=9)
    ax.set_title("같은 '나이'에서 비교하면 2023년 이후 편입분의 연체가 훨씬 빨리 쌓인다", loc="left", fontsize=13)
    ax.set_xlabel("편입 후 경과 개월")
    ax.set_ylabel("연체율 (%)")
    ax.legend(title="편입 연도", ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "02_vintage_curve.png", dpi=150)
    plt.close(fig)


def fig_watch(df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for grp in ["일반", "비율 위험", "금액 위험", "집중 관리"]:
        g = df[df.watch_group == grp]
        share = g.share_of_delinq_pct.sum()
        ax.scatter(g.delinq_rate, g.delinq_balance_eok, s=g.loan_balance_eok / 60 + 8, alpha=0.7,
                   color=GROUP_COLOR[grp], label=f"{grp} {len(g)}개 (연체잔액의 {share:.0f}%)", edgecolors="white", lw=0.5)
    ax.set_xscale("log")
    ax.set_yscale("log")
    plain = FuncFormatter(lambda v, _: f"{v:g}")   # 로그 눈금을 10^-1 대신 0.1 처럼 표시
    ax.xaxis.set_major_formatter(plain)
    ax.yaxis.set_major_formatter(plain)
    ax.set_xlabel("연체율 (%, 로그)")
    ax.set_ylabel("연체대출잔액 (억 원, 로그)")
    ax.set_title("연체율만 보면 연체금액의 21%만 잡힌다 — 금액 축을 함께 봐야 한다", loc="left", fontsize=13)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "03_watch_matrix.png", dpi=150)
    plt.close(fig)


def fig_backtest(df: pd.DataFrame) -> None:
    d = df.iloc[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    best = d.lift.max()
    colors = ["#c0392b" if v == best else "#95a5a6" for v in d.lift]
    axes[0].barh(d.rule, d.lift, color=colors)
    axes[0].axvline(1, color="#555", lw=1, ls=":")
    axes[0].set_title("적중 배수 (무작위 대비, lift)", fontsize=11)
    axes[1].barh(d.rule, d.recall_pct, color=colors)
    axes[1].set_title("미리 잡은 비율 (recall, %)", fontsize=11)
    for ax, col, fmt in [(axes[0], "lift", "{:.1f}배"), (axes[1], "recall_pct", "{:.0f}%")]:
        for y, v in enumerate(d[col]):
            ax.text(v, y, " " + fmt.format(v), va="center", fontsize=9)
    fig.suptitle("6개월 뒤 연체율 상위 10%에 새로 들어올 회차, 무엇으로 미리 알 수 있나 (2019~2026 백테스트)",
                 x=0.01, ha="left", fontsize=12)
    fig.tight_layout()
    fig.savefig(FIG / "04_backtest.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    con = connect()

    print("── 00 데이터 점검")
    run(con, "00_data_check.sql")

    trend = run(con, "01_overall_trend.sql")
    vintage = run(con, "02_vintage_curve.sql")
    watch = run(con, "03_risk_pool_extract.sql")
    backtest = run(con, "04_early_warning_backtest.sql")
    tableau = run(con, "06_tableau_extract.sql")
    con.close()

    trend.to_csv(OUT / "01_overall_trend.csv", index=False, encoding="utf-8-sig")
    vintage.to_csv(OUT / "02_vintage_curve.csv", index=False, encoding="utf-8-sig")
    watch.to_csv(OUT / "03_watch_list.csv", index=False, encoding="utf-8-sig")
    backtest.to_csv(OUT / "04_backtest.csv", index=False, encoding="utf-8-sig")
    tableau.to_csv(OUT / "tableau_pool_monthly.csv", index=False, encoding="utf-8-sig")   # 태블로 상세 탐색용

    fig_trend(trend)
    fig_vintage(vintage)
    fig_watch(watch)
    fig_backtest(backtest)

    # 핵심 숫자 — README와 보고서에 옮겨 적는다
    t = trend[trend.base_month >= "2019-01-01"]
    low, last = t.nsmallest(1, "delinq_rate").iloc[0], t.iloc[-1]
    v12 = vintage[vintage.age_m == 12].set_index("issue_year").delinq_rate
    groups = watch.groupby("watch_group").agg(pools=("series", "size"), share=("share_of_delinq_pct", "sum"))
    print("── 핵심 숫자")
    print(f"연체율 바닥 {low.base_month:%Y-%m} {low.delinq_rate:.3f}% → 최근 {last.base_month:%Y-%m} {last.delinq_rate:.3f}%"
          f" ({last.delinq_rate / low.delinq_rate:.1f}배)")
    print("편입 12개월 시점 연체율(%):", v12.round(3).to_dict())
    print("관리 구분:\n", groups.round(1).to_string())
    print("백테스트:\n", backtest.to_string(index=False))
    print(f"\n완료 → {OUT}, {FIG}")


if __name__ == "__main__":
    main()
