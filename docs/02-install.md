# 02 · 从零安装（Windows，含国内镜像）

> 本仓库**不提供**任何第三方组件的下载链接或二进制，只给「去哪拿、怎么装、怎么验」。
> 所有组件请从其官方渠道获取，并自行确认其许可证与使用条款。

## 0. 前置

- Windows 10/11 x64，普通账户（**不要全程用管理员**，见踩坑 #2）
- 一个支持 OpenAI 兼容接口的模型 Key（放环境变量，不要写进配置文件并提交）
- 一个可登录的 QQ 账号（协议端方案存在账号风险，见 `docs/04-licensing.md`）

## 1. 安装 Python（便携版）

从 python-build-standalone 的 GitHub Releases 取 3.12.x 的 Windows 版本，解压到
`%DEPLOY_ROOT%/runtime/pythons/`。**不要**用系统 Python，避免污染全局环境。

验证：`runtime/pythons/<版本>/python.exe -V`

## 2. 框架

从官方仓库获取源码包（或 release），解压到 `%DEPLOY_ROOT%/AstrBot/`。
依赖安装建议走国内源：

| 内容 | 镜像 |
|---|---|
| Python 包 | `https://pypi.tuna.tsinghua.edu.cn/simple` |
| GitHub 源码 zip / Releases | `https://ghfast.top/`、`https://ghproxy.net/` |
| 插件市场索引 | 框架内置「镜像源」选项（如 ghfast） |

安装依赖时带上 `-i` 指向清华源。**注意**：升级/重解压会覆盖本机补丁，补丁组织见 `patches/`。

## 3. 协议端（第三方）

从其**官方发布页**获取，解压到 `%DEPLOY_ROOT%/SnowLuma/`。
- 该组件为源码可见但**非商用**许可，且含专有原生模块；**不得再分发**，本仓库因此不复制任何文件。
- 其注入能力与 QQ 客户端版本强相关，客户端升级后可能需要同步升级。

## 4. 插件

在框架 WebUI 的插件市场安装。安装失败多为网络问题：
- 默认插件源在部分网络下不可达 → 切换到镜像源；
- 安装时若界面提供「镜像/代理前缀」输入框，填 `https://ghfast.top`；
- 也可用「从 URL 安装」。

插件清单与各自许可证见 `docs/04-licensing.md`。**本仓库不保存插件源码**，只记录「改了哪几个文件、改了什么行为」的补丁思路。

## 5. 本地 TTS（可选）

- 从 GPT-SoVITS 上游取代码与推理依赖（体积大，建议单独盘位）。
- 音色模型属于**运营者自备资产**，本仓库不提供，也不应公开分发（详见许可说明）。
- 首次启动加载模型较慢（约 1–2 分钟），启动脚本需等待 `9880` 就绪。

## 6. 配置

复制 `config/cmd_config.example.json` 为 `AstrBot/data/cmd_config.json`，逐项替换：
- `provider.api_key` → 用环境变量注入，不要写死；
- `dashboard.username/password` → 改成你自己的，不要用默认值；
- `dashboard.host` → 改成 `127.0.0.1`；
- `platform_settings.segmented_reply` → 分条阈值见踩坑 #8。

## 7. 验证清单

- [ ] 协议端日志出现 `connected ws://127.0.0.1:6199/ws`
- [ ] 框架 WebUI 能登录，且 `host` 不是 `0.0.0.0`
- [ ] 私聊发一条消息能收到回复
- [ ] 群里 @ 能触发、不 @ 不刷屏
- [ ] 关掉两个启动窗口后，端口全部释放
- [ ] `scripts/preflight.ps1` 在提交前跑过（结果全绿）
