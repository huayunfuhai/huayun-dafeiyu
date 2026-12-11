"""跑批：把 tools/tests 下的行为测试挨个跑一遍，汇总通过/失败。

约定：
    * 测试文件放 tools/tests/，命名 test_*.py 或 *_test.py；
    * 每个测试自己打印明细，退出码 0 = 通过（与 pytest 一致）；
    * 本脚本只负责调度与汇总，不注入任何 fixture。

用法：
    python tools\\tests\\run_all.py
    python tools\\tests\\run_all.py --only test_boundaries.py
    python tools\\tests\\run_all.py --python "%DEPLOY_ROOT%\\runtime\\pythons\\...\\python.exe"

为什么不用 pytest：这些测试是散布在部署里的独立脚本，很多会把
`%DEPLOY_ROOT%/AstrBot/data/plugins/...` 加进 sys.path，用 pytest 收集反而更脆。
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(os.environ.get("DEPLOY_ROOT") or Path(__file__).resolve().parents[2])
TESTS = Path(__file__).resolve().parent


def discover() -> list[Path]:
    files = sorted({*TESTS.glob("test_*.py"), *TESTS.glob("*_test.py")})
    return [f for f in files if f.name != Path(__file__).name]


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

    parser = argparse.ArgumentParser(description="跑 tools/tests 下全部测试")
    parser.add_argument("--only", action="append", default=None, help="只跑指定文件，可重复")
    parser.add_argument("--python", default=sys.executable, help="用哪个解释器跑")
    parser.add_argument("--timeout", type=int, default=300, help="单个测试超时秒数")
    args = parser.parse_args(argv)

    files = discover()
    if args.only:
        wanted = {name for name in args.only}
        files = [f for f in files if f.name in wanted]
    if not files:
        print(f"[WARN] {TESTS} 下没有找到测试文件")
        return 0

    print(f"发现 {len(files)} 个测试，解释器：{args.python}\n")
    results: list[tuple[str, int, float, str]] = []
    env = dict(os.environ, DEPLOY_ROOT=str(ROOT), PYTHONIOENCODING="utf-8")

    for path in files:
        start = time.time()
        try:
            completed = subprocess.run(
                [args.python, str(path)],
                cwd=str(ROOT), env=env, timeout=args.timeout,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            code, tail = completed.returncode, (completed.stdout or "")[-400:]
            if code != 0 and not tail:
                tail = (completed.stderr or "")[-400:]
        except subprocess.TimeoutExpired:
            code, tail = 124, f"超时（>{args.timeout}s）"
        except OSError as error:
            code, tail = 125, str(error)
        elapsed = time.time() - start
        results.append((path.name, code, elapsed, tail))
        flag = "PASS" if code == 0 else "FAIL"
        print(f"[{flag}] {path.name}  ({elapsed:.1f}s, exit={code})")

    failed = [item for item in results if item[1] != 0]
    print(f"\n{len(results)} 个测试：通过 {len(results) - len(failed)}，失败 {len(failed)}")
    for name, code, _, tail in failed:
        print(f"\n--- {name} (exit={code}) ---")
        print(tail.strip())
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
