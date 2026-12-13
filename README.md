# huayun-dafeiyu · 自托管 QQ 机器人 · 部署框架与运维手册

一套跑在 Windows 上的自托管机器人部署方案：**方法、参数、踩坑记录、补丁与自建脚本**。
不是成品，也不含任何角色设定、聊天数据、第三方源码或密钥。

| | |
|---|---|
| 仓库状态 | 私有 · 自用版本管理 |
| 目标环境 | Windows 10/11 x64 · 普通（非管理员）账户 |
| 框架 | AstrBot `4.29.4`（AGPL-3.0）|
| 协议端 | 第三方 OneBot v11 实现（源码可见·非商用 EULA）|
| 语音 | 本地 GPT-SoVITS 推理 |
| 模型 | 任意 OpenAI 兼容接口（Key 走环境变量）|

---

## 1. 这套系统实际能做什么

不写「像人一样聊天」这种话，按机制列：

| 能力 | 落点 | 说明 |
|---|---|---|
| 私聊 / 群聊接入 | 协议端 → 反向 WS → 框架 | OneBot v11 事件，单账号多会话 |
| 短期记忆 | 历史窗口（按轮截断） | 直接决定 token 成本，见 `docs/journal/04` |
| 长期记忆 | 事实库 + 检索 + 整理批次 | 记忆过期、来源、人审都在这一层 |
| 主动联系 | 日程 / 提醒 / 睡前 | 由宿主定时驱动，不是模型自己决定 |
| 语音回复 | 本地 TTS | 后台合成、正文先发；失败降级为纯文字 |
| 表情与配图 | 表情库 + 语境打分 | 有门槛与风控；不是每轮都发 |
| 群聊治理 | 唤醒判定 → 语境 → 频率 → 长度 | 四层闸门，见 `docs/journal/06` |
| 睡眠 / 静默 | 准入分支 | 不生成、不写记忆，只留一条账本，见 `docs/journal/07` |
| 出站审计 | 回复落库前 | 敏感词、格式、重复、泄漏守卫，见 `docs/journal/08` |
| 学习与审核 | 表达 / 行为候选 | 进待审队列，人工或自决两档 |
| 运维 | 体检 / 用量 / 清理 | 全在 `tools/`，只读为大头 |

## 2. 架构与一条消息的路径

```
QQ 客户端(NTQQ) ──注入──▶ OneBot 协议端 ──反向 WebSocket──▶ AstrBot ──▶ 大模型 API
                           :5099 WebUI                     :6185 WebUI
                           :3000 / :3001 OneBot            :6199 反向 WS
                                                                │
                                                                └──▶ 本地 TTS :9880

一条消息：
  协议端事件 → 准入闸门（好友/群/@/概率/睡眠）→ 提示词组装（人格 + 记忆 + 当日状态 + 历史）
  → 模型 → 出站审计（敏感词/长度/格式/重复）→ 分条发送 → 协议端 → QQ
```

端口职责、配置落点、启动顺序见 [`docs/01-architecture.md`](docs/01-architecture.md)。

## 3. 用到的第三方组件与插件

**本仓库不包含下列任何源码或二进制**，只做「安装指引 + 补丁（diff）+ 配置模板」。
清单里的版本是实盘跑通的组合，许可证一栏来自各包自带的 LICENSE 文件（或「无」= 未附许可证，视为保留所有权利）。

### 3.1 框架与运行时

| 组件 | 版本 | 许可证 | 本仓库是否含源码 |
|---|---|---|---|
| AstrBot | 4.29.4 | **AGPL-3.0** | ❌ 只给 `patches/` 的 diff |
| 一个 OneBot v11 协议端 | 2.x | 源码可见·**非商用** + 专有原生模块 | ❌ 完全不含（连配置模板也只给结构说明）|
| GPT-SoVITS | 上游 | 上游开源许可 | ❌ |
| Python 运行时 | 3.12 便携版 | PSF | ❌ 由脚本自取 |

### 3.2 插件（6 个，均为第三方）

| 插件包名 | 版本 | 作者 | 许可证 | 职责 | 源码在仓库? |
|---|---|---|---|---|---|
| `astrbot_plugin_private_companion` | 7.1.0 | menglimi | **无 LICENSE 文件** | 主对话管线：连续会话、记忆、生活日程、主动联系，自带 WebUI 管理页 | ❌ |
| `astrbot_plugin_memorix` | 1.4.0 | 薄暝 | **AGPL-3.0** | 检索式记忆（图文 + 向量），可关自动注入、当检索备份 | ❌ |
| `astrbot_plugin_isolated_memory` | 2.0.0 | iris1598 | **无 LICENSE 文件** | 好感度数值与关系卡片（可只算数值、不注入提示词）| ❌ |
| `astrbot_plugin_relationship` | 3.1.3 | Zhalslar | **AGPL-3.0** | 好友申请审批、陌生人拦截、好友/群管理工具 | ❌ |
| `astrbot_plugin_smart_imagechat_hub` | 2.8.6 | 青尘工作室 | **GPL-3.0** | 表情包库、图片标签、按语境选图与配图 | ❌ |
| `astrbot_plugin_universal_tts` | 1.3.9 | 某不科学的高数 | **AGPL-3.0** | TTS 桥接：把回复文本交给本地/远程语音引擎 | ❌ |

> 为什么一个都不复制：
> AGPL / GPL 会带来传染性义务；未附许可证的两个默认「保留所有权利」，连改编再分发都不行。
> 所以本仓库对插件只做一件事——**描述改了哪个文件、改了什么行为**（补丁思路），不贴代码。

### 3.3 插件分工的三条经验

1. **记忆只能有一套。** 多个插件各自往提示词里塞记忆，会既费 token 又互相矛盾；留主记忆，其余降级为「数据在、嘴闭着」。
2. **情绪/好感要有单一来源。** 两个插件同时注入关系与心境，回复会打架。
3. **人设只有一个真相源。** 要么框架的人格库，要么插件里的角色档案，别两边各写一份。

## 4. 目录结构

```
.
├─ README.md                 本文件
├─ docs/
│  ├─ 01-architecture.md     组件、端口、拓扑、配置落点
│  ├─ 02-install.md          从零安装（含国内镜像）
│  ├─ 03-pitfalls.md         踩坑索引（技术向）
│  ├─ 04-licensing.md        许可证清单、分发边界、形象素材红线
│  ├─ 05-workflow.md         日常更新流程（自检 → 提交 → 推送）
│  ├─ journal/               10 篇脱敏技术笔记
│  └─ demo/                  构造的交互示例（非真实记录，AI 生成）
├─ scripts/
│  ├─ launch/                启动脚本（纯 ASCII + CRLF，等端口就绪）
│  ├─ preflight.ps1          提交前自检：密钥 / 号码 / 大文件 / 禁用类型
│  └─ redact.ps1             文档脱敏（只写副本，绝不原地改）
├─ patches/astrbot/          对 AstrBot 4.29.4 的 7 个补丁（diff）
├─ tools/                    自建脚本：体检 / 用量 / 历史窗口 / 清理 / 语音 / 跑批
└─ config/                   配置模板（全占位，不含真实值）
```

## 5. 快速开始

详见 [`docs/02-install.md`](docs/02-install.md)，这里是骨架：

1. 装 Python 3.12 便携版到 `%DEPLOY_ROOT%\runtime\pythons\`；
2. 按官方渠道取框架与协议端（**本仓库不提供下载**），解到 `%DEPLOY_ROOT%`；
3. 装依赖走国内源（清华 pypi、GitHub 镜像前缀）；
4. 用 `config/cmd_config.example.json` 生成自己的配置，**Key 走环境变量**；
5. 在框架后台装上面那 6 个插件（插件市场，失败先切镜像源）；
6. 启动 `scripts/launch/0-start-all.bat`，验证：协议端 `connected`、WebUI 能登录、私聊一条能回。

## 6. 本仓库包含 / 不包含

| ✅ 包含 | ❌ 不包含 |
|---|---|
| 部署方法、参数语义、踩坑记录 | 角色设定 / 人格卡 / 关系与边界文案 |
| 对框架的补丁（仅 diff） | 框架与插件的源码、二进制 |
| 自建运维与测试脚本 | 运行库、模型权重、音色模型 |
| 配置模板（占位值） | 任何数据库、聊天记录、截图 |
| 构造的交互示例（标注 AI 生成）| 任何密钥、账号、群号、真人照 |

## 7. 文档导航

| 想知道 | 去哪 |
|---|---|
| 端口、拓扑、配置在哪个文件 | [01-architecture](docs/01-architecture.md) |
| 从零怎么装、镜像怎么填 | [02-install](docs/02-install.md) |
| 出问题先查什么 | [03-pitfalls](docs/03-pitfalls.md) · [journal/](docs/journal/) |
| 哪些东西不能上传、为什么 | [04-licensing](docs/04-licensing.md) |
| 改完怎么提交 | [05-workflow](docs/05-workflow.md) |
| 已固定的经验（10 篇） | [journal/README](docs/journal/README.md) |

## 8. 这份部署最值钱的五条经验（速览）

1. **批处理必须 CRLF + 纯 ASCII**，否则 `cmd` 解析错行、中文变乱码（[01](docs/journal/01-launcher-pitfalls.md)）。
2. **不要用管理员跑**；提权一次之后 `data` 目录可能连自己都读不了（[02](docs/journal/02-permissions-after-elevation.md)）。
3. **token 的三个大头是历史重发、图片、缓存命中**，不是工具定义（[04](docs/journal/04-token-budget.md)）。
4. **「要不要生成」放准入层，「怎么说」才给模型**——睡眠、静默、群聊都靠这条（[06](docs/journal/06-group-admission.md) / [07](docs/journal/07-sleep-gate.md)）。
5. **给模型一个「不接」的合法出口**，否则它会用别的方式表达（[08](docs/journal/08-outbound-leak-guard.md)）。

## 9. 合规与边界

- **第三方组件**按各自许可证使用；本仓库仅以文档、补丁（diff）、安装指引的方式引用，不复制源码、不打包二进制。详见 [`docs/04-licensing.md`](docs/04-licensing.md)；
- **协议端是非官方方案**，可能违反平台用户协议并带来账号风险；本仓库不提供「如何注入 / 如何绕过风控」的操作步骤；
- **不含个人信息**：账号、群号、好友号在仓库里一律是占位符；`scripts/preflight.ps1` 会把红线变成可执行的检查；
- **示例对话**全部为构造或改写内容，标注为 AI 生成，符合《人工智能生成合成内容标识办法》的标识要求；
- **形象素材**（立绘、真人照、第三方同人图）一律不入库，理由见 [04-licensing §5](docs/04-licensing.md)。

## 10. 更新流程

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\preflight.ps1   # 必须全绿
git add -A ; git commit -m "docs: 一句话说明"
git push
```

分支只有 `main`，历史保留不 squash。详见 [`docs/05-workflow.md`](docs/05-workflow.md)。

## 11. 许可证

| 范围 | 许可证 |
|---|---|
| 代码（`scripts/`、`tools/`）| MIT |
| 文档（`docs/`、本文件）| CC BY-NC-SA 4.0 |
| 补丁（`patches/`）| AGPL-3.0（因为改的是 AGPL 组件）|

本仓库不对任何第三方组件作出授权；引用第三方名称仅用于说明依赖关系（nominative use），
与各作者无从属或背书关系。用之前请自己读一遍对方的许可证。
