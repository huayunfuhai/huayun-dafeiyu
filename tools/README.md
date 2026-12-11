# tools/ · 自建运维脚本

本目录只放**你自己写的**脚本，不放任何第三方代码，也不放任何真实账号/口令/路径。
所有脚本的部署根目录统一按这个顺序解析：`DEPLOY_ROOT` 环境变量 → 本文件上级目录。

## 收录清单

| 脚本 | 分组 | 会不会改东西 | 说明 |
|---|---|---|---|
| `check/doctor.py` | 只读自检 | 否 | 进程/端口/关键文件/磁盘/日志尾部体检，`WARN`/`BAD` 分级 |
| `check/usage_report.py` | 只读自检 | 否 | 直接读用量库，按天汇总输入/缓存/输出 token，可选估算费用 |
| `ops/set_history_window.py` | 会改配置 | **是** | 走 WebUI API 调历史轮数（最便宜的省 token 旋钮），写完读盘校验 |
| `ops/prune_logs.py` | 会删文件 | **是**（默认演练） | 按天清理日志/临时媒体；数据库与模型在保护名单里 |
| `voice/analyze_intonation.py` | 语音调参 | 否 | 句尾上扬量化（需 librosa；用 TTS 的虚拟环境跑） |
| `tests/run_all.py` | 回归测试 | 否 | 调度 `tools/tests/` 下的独立测试并汇总 |

## 收录规则

1. 路径一律用 `DEPLOY_ROOT` 或相对路径，**不写死盘符**。
2. 不出现任何真实账号、群号、口令、API Key；口令从环境变量或 `getpass` 取。
3. 文件头写清「做什么 / 怎么跑 / 会改什么」；有副作用的必须标注（**会花钱、会外发、会删文件**）。
4. 收进来之前跑一遍 `scripts/preflight.ps1`。

## 故意的没收进来两类

1. **插件耦合的回归测试**：大量脚本直接 `import` 私有插件的 `astrbot_host.*` / `companion_v2.*`
   模块来断言行为。那部分代码属第三方且未附许可证，测试里又嵌着真实号码与昵称——
   既不应公开分发，也不该借测试把插件内部接口抄一遍。想留就留在本地分支。
2. **一次性排障脚本**：验证完就过期的探针（请求体量探针、图片入库诊断、某个 bug 的临时复现）。
   留在仓库里只会让下次排障时误信旧结论。

## 跑法

```powershell
set DEPLOY_ROOT=<你的部署根目录>
python tools\check\doctor.py
python tools\check\usage_report.py --days 7
python tools\ops\set_history_window.py 16      # 会改配置，需 WebUI 账号
python tools\ops\prune_logs.py                 # 默认演练
python tools\tests\run_all.py
```
