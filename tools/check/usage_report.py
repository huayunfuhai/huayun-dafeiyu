"""用量报表（只读）：按天汇总框架 data_v4.db 里的 provider_stats，算 token 与估算费用。

不依赖任何插件模块，只读数据库；机器人运行时也能跑（SQLite 只读模式，不加写锁）。

用法：
    python tools\\check\\usage_report.py
    python tools\\check\\usage_report.py --days 30
    python tools\\check\\usage_report.py --price-in 2.0 --price-out 8.0   # 元 / 百万 token

说明：
    * 单价请按你实际使用的模型服务商价目表填，本脚本不内置任何厂商价格；
    * 缓存命中与非命中分开统计，便于判断「上下文膨胀」是否真在花钱；
    * 库文件路径默认 %DEPLOY_ROOT%/AstrBot/data/data_v4.db，可用 --db 覆盖。
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(os.environ.get("DEPLOY_ROOT") or Path(__file__).resolve().parents[2])
DEFAULT_DB = ROOT / "AstrBot" / "data" / "data_v4.db"


def query(db_path: Path, days: int):
    """按 (日期, 模型) 汇总 token。返回 (rows, since)。

    rows 每项：(day, model, input_other, input_cached, output)
    """
    since = (datetime.now(timezone.utc) - timedelta(days=days)).replace(tzinfo=None)
    connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=10)
    try:
        rows = connection.execute(
            """SELECT substr(created_at, 1, 10) AS day,
                      provider_model,
                      SUM(token_input_other), SUM(token_input_cached), SUM(token_output)
                 FROM provider_stats
                WHERE created_at >= ?
                GROUP BY day, provider_model
                ORDER BY day DESC, provider_model""",
            (since.isoformat(sep=" "),),
        ).fetchall()
    finally:
        connection.close()
    return rows, since


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

    parser = argparse.ArgumentParser(description="用量与估算费用（只读）")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="data_v4.db 路径")
    parser.add_argument("--days", type=int, default=7, help="统计最近多少天")
    parser.add_argument("--price-in", type=float, default=0.0, help="输入单价 元/百万 token")
    parser.add_argument("--price-out", type=float, default=0.0, help="输出单价 元/百万 token")
    args = parser.parse_args(argv)

    db_path = Path(args.db)
    if not db_path.is_file():
        print(f"[BAD] 找不到数据库：{db_path}")
        return 2

    try:
        rows, since = query(db_path, args.days)
    except sqlite3.Error as error:
        print(f"[BAD] 查询失败：{error}")
        return 2
    if not rows:
        print(f"最近 {args.days} 天没有记录（自 {since.date()} 起）。")
        return 0

    total_in = total_cached = total_out = 0
    print(f"{'日期':<12}{'模型':<28}{'输入(未命中)':>14}{'输入(命中)':>13}{'输出':>10}")
    print("-" * 80)
    for day, model, input_other, input_cached, output in rows:
        input_other = input_other or 0
        input_cached = input_cached or 0
        output = output or 0
        total_in += input_other
        total_cached += input_cached
        total_out += output
        print(f"{day:<12}{str(model)[:26]:<28}{input_other:>14,}{input_cached:>13,}{output:>10,}")

    print("-" * 80)
    hit_rate = (total_cached / (total_in + total_cached) * 100) if (total_in + total_cached) else 0.0
    print(f"合计：未命中输入 {total_in:,} / 命中输入 {total_cached:,} / 输出 {total_out:,}")
    print(f"缓存命中率：{hit_rate:.1f}%")

    if args.price_in or args.price_out:
        cost = (total_in + total_cached) / 1_000_000 * args.price_in \
             + total_out / 1_000_000 * args.price_out
        print(f"估算费用：{cost:.2f} 元（按 输入 {args.price_in} / 输出 {args.price_out} 元每百万 token）")
    else:
        print("未提供单价，跳过费用估算（--price-in / --price-out）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
