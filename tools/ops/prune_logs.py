"""按天清理运行残留（日志、临时媒体、崩溃转储）。默认只演练，不删。

用法：
    python tools\\ops\\prune_logs.py                 # 看会删什么、能省多少
    python tools\\ops\\prune_logs.py --apply         # 真删
    python tools\\ops\\prune_logs.py --days 7 --apply

默认目录（存在才处理）：
    %DEPLOY_ROOT%/AstrBot/data/logs
    %DEPLOY_ROOT%/AstrBot/data/temp
    %DEPLOY_ROOT%/logs
    %DEPLOY_ROOT%/runtime/lfs_*.log

**不碰**：数据库、记忆目录、插件 data、任何 .db/.sqlite3/.pth，即使它们很老。
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import os
from pathlib import Path
import sys

ROOT = Path(os.environ.get("DEPLOY_ROOT") or Path(__file__).resolve().parents[2])
DEFAULT_DIRS = (
    ROOT / "AstrBot" / "data" / "logs",
    ROOT / "AstrBot" / "data" / "temp",
    ROOT / "logs",
)

#: 这些扩展名一律不删（数据与模型）
KEEP_EXT = {".db", ".db-shm", ".db-wal", ".sqlite3", ".sqlite", ".pth", ".pt", ".onnx", ".safetensors"}


def human(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def collect(dirs, days: int):
    cutoff = datetime.now() - timedelta(days=days)
    victims: list[tuple[Path, int, datetime]] = []
    for base in dirs:
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() in KEEP_EXT:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            when = datetime.fromtimestamp(stat.st_mtime)
            if when < cutoff:
                victims.append((path, stat.st_size, when))
    return victims


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

    parser = argparse.ArgumentParser(description="按天清理运行残留（默认演练）")
    parser.add_argument("--days", type=int, default=30, help="保留最近多少天")
    parser.add_argument("--apply", action="store_true", help="真的删除")
    parser.add_argument("--dir", action="append", default=None, help="额外/替代目录，可重复")
    args = parser.parse_args(argv)

    dirs = [Path(d) for d in args.dir] if args.dir else [d for d in DEFAULT_DIRS if d.is_dir()]
    if not dirs:
        print("[WARN] 没有可清理的目录")
        return 0

    victims = collect(dirs, args.days)
    total = sum(size for _, size, _ in victims)
    print(f"扫描目录 {len(dirs)} 个；{args.days} 天以前的文件 {len(victims)} 个，共 {human(total)}")
    for path, size, when in sorted(victims, key=lambda item: item[2])[:20]:
        print(f"  {when:%Y-%m-%d}  {human(size):>9}  {path}")
    if len(victims) > 20:
        print(f"  … 其余 {len(victims) - 20} 个略")

    if not args.apply:
        print("\n演练模式：什么都没删。加 --apply 才会真删。")
        return 0

    removed = failed = 0
    for path, _, _ in victims:
        try:
            path.unlink()
            removed += 1
        except OSError as error:
            failed += 1
            print(f"[WARN] 删除失败 {path}: {error}")
    print(f"\n已删除 {removed} 个，失败 {failed} 个，释放约 {human(total)}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
