"""环境体检（只读）：进程、端口、关键文件、磁盘、日志尾部。

把「出事时手工排查」变成一条命令。不改任何文件、不发任何消息、不调模型。

用法：
    python tools\\check\\doctor.py
    python tools\\check\\doctor.py --log-lines 400 --verbose

结论分三级：OK / WARN（能跑但值得看一眼）/ BAD（现在大概率是坏的）。

部署根目录按以下顺序确定：
    1) 环境变量 DEPLOY_ROOT
    2) 本文件上两级（%DEPLOY_ROOT%\\tools\\check\\doctor.py）
"""

from __future__ import annotations

import argparse
from collections import Counter
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(os.environ.get("DEPLOY_ROOT") or Path(__file__).resolve().parents[2])
ASTRBOT = ROOT / "AstrBot"
CONFIG_DIR = ASTRBOT / "data" / "config"
DB_PATH = ASTRBOT / "data" / "data_v4.db"
PYTHON = ROOT / "runtime" / "pythons" / os.environ.get("RUNTIME_PY", "cpython-3.12.16-windows-x86_64-none") / "python.exe"

#: 本部署占用的端口（port, 说明, 该起它的脚本）
PORTS = (
    (6185, "framework WebUI", "start-astrbot.bat"),
    (6199, "reverse WS（给协议端连）", None),
    (3000, "OneBot HTTP", "start-snowluma.bat"),
    (3001, "OneBot WS", None),
    (5099, "协议端 WebUI", None),
    (9880, "本地 TTS", "start-gpt-sovits-ja.bat"),
)

FINDINGS: list[dict[str, str]] = []


def note(level: str, name: str, detail: str = "", hint: str = "") -> None:
    """记录一条体检结论，非 OK 的即时打印。"""
    FINDINGS.append({"level": level, "name": name, "detail": detail, "hint": hint})
    if level != "OK":
        print(f"[{level}] {name}")
        if detail:
            print(f"       {detail}")
        if hint:
            print(f"       -> {hint}")


def _psutil():
    try:
        import psutil  # noqa: PLC0415
    except ImportError:
        return None
    return psutil


def listening_ports() -> dict[tuple[int, str], int]:
    """{(port, addr): pid}；读不到就返回空表，体检不该因为权限中断。"""
    psutil = _psutil()
    if psutil is None:
        return {}
    result: dict[tuple[int, str], int] = {}
    try:
        for connection in psutil.net_connections(kind="inet"):
            if connection.status == psutil.CONN_LISTEN and connection.laddr:
                result[(connection.laddr.port, connection.laddr.ip)] = connection.pid
    except (OSError, AttributeError):
        return {}
    return result


def process_name(pid: int) -> str:
    psutil = _psutil()
    if psutil is None:
        return ""
    try:
        process = psutil.Process(pid)
        return f"{process.name()} {' '.join(process.cmdline())[:120]}".strip()
    except (OSError, AttributeError):
        return ""


def check_python() -> None:
    if PYTHON.is_file():
        note("OK", "自带 Python", str(PYTHON))
    else:
        note("BAD", "自带 Python 缺失", str(PYTHON),
             "框架起不来；重新解一份 runtime\\pythons，或用别的解释器跑")


def check_framework_instances() -> None:
    """重复启动会让新旧实例抢同一个库和端口（踩过）。"""
    psutil = _psutil()
    if psutil is None:
        note("WARN", "进程检查跳过", "psutil 不可用")
        return
    # Windows 有时回报不带盘符的路径，所以用「去掉盘符的根目录片段」做包含判断
    root_tail = str(ROOT).replace("/", "\\").casefold()
    root_tail = root_tail[2:] if root_tail[1:2] == ":" else root_tail
    found: list[tuple[int, str]] = []
    for process in psutil.process_iter(["pid", "cmdline", "cwd", "exe"]):
        try:
            command = " ".join(process.info.get("cmdline") or [])
            location = (
                str(process.info.get("cwd") or "") + " " + str(process.info.get("exe") or "")
            ).replace("/", "\\").casefold()
        except (OSError, TypeError, AttributeError):
            continue
        if "main.py" in command and root_tail in location:
            found.append((process.info.get("pid"), command[:140]))
    if not found:
        note("BAD", "框架没在运行", "没有找到 main.py 进程", "双击 start-astrbot.bat")
    elif len(found) == 1:
        note("OK", "框架单实例", f"PID {found[0][0]}")
    else:
        note("BAD", f"框架有 {len(found)} 个实例",
             "; ".join(f"PID {pid}" for pid, _ in found),
             "重复实例会抢端口并重复加载插件；先全部结束，再只起一个")


def _address_public(held: list[tuple[str, int]]) -> bool:
    return any(addr not in ("127.0.0.1", "::1") and not addr.startswith("127.")
               for addr, _ in held)


def check_ports(log) -> None:
    ports = listening_ports()
    if not ports:
        note("WARN", "端口探测跳过", "psutil 读不到连接表")
        return
    owners: dict[int, list[tuple[str, int]]] = {}
    for (port, address), pid in ports.items():
        owners.setdefault(port, []).append((address, pid))
    for port, label, script in PORTS:
        held = owners.get(port) or []
        if not held:
            note("WARN", f"{port} 没起来", label,
                 f"要它的话双击 {script}" if script else "")
        elif _address_public(held):
            note("WARN", f"{port} 对外网暴露", label,
                 "只在需要局域网访问时绑 0.0.0.0，否则改成 127.0.0.1")
        else:
            log(f"  · {port} {label} <- {process_name(held[0][1])[:80]}")
            note("OK", f"{port} {label}", ", ".join(sorted({a for a, _ in held})))


def check_files() -> None:
    for path, label, required in (
        (ASTRBOT / "data" / "cmd_config.json", "框架主配置", True),
        (DB_PATH, "用量库 data_v4.db", False),
        (CONFIG_DIR, "插件配置目录", False),
        (ROOT / "start-astrbot.bat", "框架启动脚本", True),
    ):
        if path.exists():
            note("OK", label, str(path))
        elif required:
            note("BAD", f"{label} 缺失", str(path), "对照 docs/02-install.md 补齐")
        else:
            note("WARN", f"{label} 不存在", str(path))


def check_disk() -> None:
    try:
        usage = shutil.disk_usage(str(ROOT))
    except OSError as error:
        note("WARN", "磁盘检查失败", str(error))
        return
    free_gb = usage.free / (1024 ** 3)
    total_gb = usage.total / (1024 ** 3)
    level = "OK" if free_gb > 5 else "WARN" if free_gb > 1 else "BAD"
    note(level, "磁盘剩余", f"{free_gb:.1f} / {total_gb:.1f} GB", "清日志与临时媒体文件")


def check_log(lines: int) -> None:
    path = ASTRBOT / "data" / "logs" / "astrbot.log"
    if not path.is_file():
        note("WARN", "日志文件不存在", str(path), "看主配置里的 log_file_path")
        return
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - 400_000))
            tail = handle.read().decode("utf-8", errors="replace").splitlines()
    except OSError as error:
        note("WARN", "日志读取失败", str(error))
        return
    tail = tail[-lines:]
    errors = [line for line in tail if "Traceback" in line or "[ERRO]" in line or " ERROR " in line]
    if not errors:
        note("OK", "日志尾部无报错", f"最近 {len(tail)} 行干净")
        return
    kinds: Counter[str] = Counter()
    for line in errors:
        if "端口" in line and "占用" in line:
            kinds["端口被占用"] += 1
        elif "Traceback" in line:
            kinds["Traceback"] += 1
        elif "ConnectionResetError" in line or "10054" in line:
            kinds["连接重置（常为闲置断连）"] += 1
        else:
            kinds["其它"] += 1
    summary = "、".join(f"{k}×{v}" for k, v in kinds.most_common())
    note("WARN", "日志尾部有报错", f"最近 {len(tail)} 行里 {len(errors)} 条：{summary}",
         f"打开 {path} 看最后一条")
    print("       最后一条：" + errors[-1][:200])


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    parser = argparse.ArgumentParser(description="环境体检（只读）")
    parser.add_argument("--log-lines", type=int, default=300)
    parser.add_argument("--verbose", action="store_true", help="把通过的检查也打出来")
    args = parser.parse_args(argv)

    def log(text: str) -> None:
        if args.verbose:
            print(text)

    print("== 进程 ==");    check_python(); check_framework_instances()
    print("== 端口 ==");    check_ports(log)
    print("== 文件 ==");    check_files()
    print("== 磁盘 ==");    check_disk()
    print("== 日志 ==");    check_log(args.log_lines)

    bad = [x for x in FINDINGS if x["level"] == "BAD"]
    warn = [x for x in FINDINGS if x["level"] == "WARN"]
    ok = len(FINDINGS) - len(bad) - len(warn)
    print(f"\n共 {len(FINDINGS)} 项：正常 {ok}，提示 {len(warn)}，异常 {len(bad)}")
    for item in bad + warn:
        print(f"  [{item['level']}] {item['name']}" + (f"：{item['detail']}" if item["detail"] else ""))
        if item["hint"]:
            print(f"        -> {item['hint']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
