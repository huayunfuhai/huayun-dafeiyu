"""调整框架在模型上下文里保留多少轮历史（走 WebUI 的 API，不直接改磁盘文件）。

为什么不用「读 JSON 改字段再写回」：PowerShell 的 JSON 往返会把所有非 ASCII 值
弄坏（实测），所以统一走 API；写盘后再读一遍做校验。

用法：
    set ASTRBOT_USER=admin
    set ASTRBOT_PASSWORD=你的密码
    python tools\\ops\\set_history_window.py 16
    python tools\\ops\\set_history_window.py -1      # 不限制（框架默认）

参数：
    位置参数 turns   保留最近多少轮（一轮 = 一问一答）
    --api            默认 http://127.0.0.1:6185
    --config         默认 %DEPLOY_ROOT%/AstrBot/data/cmd_config.json（仅用于校验）

注意：max_turns 直接决定每轮重发的历史体积，是最便宜的省 token 旋钮。
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import sys
import urllib.request

ROOT = Path(os.environ.get("DEPLOY_ROOT") or Path(__file__).resolve().parents[2])
DEFAULT_CONFIG = ROOT / "AstrBot" / "data" / "cmd_config.json"
DEFAULT_API = "http://127.0.0.1:6185"


def call(api: str, path: str, method: str = "GET", payload=None, token: str | None = None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(api + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="设置历史保留轮数")
    parser.add_argument("turns", type=int, help="保留最近多少轮；-1 表示不限制")
    parser.add_argument("--api", default=os.environ.get("ASTRBOT_API", DEFAULT_API))
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--user", default=os.environ.get("ASTRBOT_USER", ""))
    parser.add_argument("--password", default=os.environ.get("ASTRBOT_PASSWORD", ""))
    args = parser.parse_args(argv)

    user = args.user or input("WebUI 用户名: ").strip()
    credential = (args.password or "").strip() or getpass.getpass("WebUI 密码（不回显）: ")
    if not user or not credential:
        print("[BAD] 需要用户名与密码（可用 ASTRBOT_USER / ASTRBOT_PASSWORD 环境变量）")
        return 2

    token = call(args.api, "/api/auth/login", "POST",
                 {"username": user, "password": credential})["data"]["token"]
    config = call(args.api, "/api/config/get", token=token)["data"]["config"]

    compression = (
        config.setdefault("agent_runner", {})
        .setdefault("config", {})
        .setdefault("compression", {})
    )
    print("before: max_turns=%s trim_turns=%s overflow=%s" % (
        compression.get("max_turns"), compression.get("trim_turns"),
        compression.get("overflow_strategy")))

    compression["max_turns"] = args.turns
    compression.setdefault("trim_turns", 2)

    result = call(args.api, "/api/config/astrbot/update", "POST",
                  {"config": config, "conf_id": "default"}, token)
    print("save:", result.get("status"), result.get("message"))

    saved = call(args.api, "/api/config/get", token=token)["data"]["config"] \
        ["agent_runner"]["config"]["compression"]
    print("after : max_turns=%s trim_turns=%s" % (saved.get("max_turns"), saved.get("trim_turns")))

    config_path = Path(args.config)
    if config_path.is_file():
        with config_path.open(encoding="utf-8-sig") as handle:
            on_disk = json.load(handle)["agent_runner"]["config"]["compression"]
        print("disk  : max_turns=%s trim_turns=%s" % (
            on_disk.get("max_turns"), on_disk.get("trim_turns")))
    else:
        print(f"[WARN] 校验跳过：{config_path} 不存在")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
