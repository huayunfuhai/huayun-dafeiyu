# patches/ · 只存 diff，不存上游代码

## 为什么不把改过的源码放进来

1. **许可证**：上游是 AGPL-3.0。整包复制会把许可证义务一起搬进本仓库，且每次升级都要重新解冲突。
2. **体积**：框架 + 前端产物 + 依赖几百 MB，远超一个文档仓库该有的体量。
3. **可读性**：别人（包括三个月后的你）只想知道「改了哪几行、为什么改」。

## 基线

本目录的补丁全部针对 **AstrBot 4.29.4 上游源码**（与 `pyproject.toml` 的 version 一致）。
生成方式：上游包解到临时目录 → `git init` 提交为基线 → 覆盖成本机文件 → `git diff --cached --output=`。
已用 `git apply --check --reverse` 逐个校验过。

## 应用

```bash
cd AstrBot
git apply ../patches/astrbot/2026-11-03-02-log-sink-fallback.patch
```

不熟 git 的话 `patch -p1 < xxx.patch` 也可以。补丁路径带 `a/` `b/` 前缀，
所以要在**框架源码根目录**下应用（补丁里写的是 `astrbot/...`）。

## 清单

| 补丁 | 改动文件 | 作用 |
|---|---|---|
| `2026-11-02-01-tempfile-compat.patch` | `astrbot/__init__.py`、`astrbot/tempfile_compat.py`（新增） | `mkdtemp` 用 `0o700` 建目录，在受限令牌下连创建者都进不去（`WinError 5`）；换成 `os.makedirs` 实现，一处覆盖 14 个调用点 |
| `2026-11-03-02-log-sink-fallback.patch` | `astrbot/core/log.py` | loguru `enqueue=True` 依赖命名管道，被拒时退回同步写，避免日志只进内存、文件一直空 |
| `2026-11-03-03-message-send-policy.patch` | `astrbot/core/utils/message_send_policy.py`（新增） | 4.29.4 缺这个模块，按新版规范写的插件会 `No module named ...` 加载失败；补一份兼容实现 |
| `2026-11-03-04-plugin-mirror.patch` | `astrbot/core/star/updater.py`、`star_manager.py` | 插件安装/更新对 GitHub 地址自动加镜像前缀；区分「仓库主页」与「压缩包直链」；暂存目录改用 `makedirs`（**GitHub 直连正常时可不打这条**）|
| `2026-11-03-05-update-check-guard.patch` | `astrbot/core/zip_updater.py`、`dashboard/api/updates.py` | 更新检查失败不再让进程退出；HTTP 超时 30s → 8s |
| `2026-11-06-06-openai-payload.patch` | `astrbot/core/provider/sources/openai_source.py` | ① 请求体量探针（`tools` 体积要合并 `extra_body`）② 清理正文残留的 DSML 标记 ③ 历史图片替换成占位文本（每张图每轮重发很贵） |
| `2026-11-14-07-group-reply-cap.patch` | `astrbot/core/pipeline/result_decorate/stage.py` | 群聊回复最多 2 个气泡：按句号分段会连发 3–4 条，看着像刷屏 |

> 07 这条在最初的部署记录里没有登记，是这次做基线比对时才发现的第 10 处改动。
> 06 里的「请求体量探针」是临时诊断，长期保留等于每轮多写一行日志，可按需删掉那一段。

## 许可

补丁是对 AGPL 组件的修改，**本身仍属 AGPL 衍生作品**，随本仓库以 AGPL-3.0 提供；
不要并入本仓库的 MIT 部分（`scripts/`、`tools/`）。

## 升级后怎么办

1. 拿新版本源码重解一份；
2. 逐个 `git apply` 上面的补丁；
3. 冲突的文件按补丁里的注释重新判断——每处都写了「为什么改」，不是黑箱。
