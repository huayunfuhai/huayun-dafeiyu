# patches/ · 只存 diff，不存上游代码

## 为什么不直接把改过的源码放进来

1. **许可证**：上游是 AGPL-3.0。整包复制会把许可证义务一起搬进本仓库，而且你每次升级都要重新解决冲突。
2. **体积**：框架 + 前端产物 + 依赖约几百 MB，远超一个文档仓库该有的体量。
3. **可读性**：别人（包括三个月后的你）只想知道「改了哪几行、为什么改」。

## 生成方式

在上游仓库里改完之后：

```bash
git diff > patches/astrbot/<主题>.patch            # 一次改动一个 patch
git diff --stat                                     # 先看范围
```

命名规则：`<日期>-<组件>-<一句话主题>.patch`，例如 `2026-11-10-astrbot-update-check-guard.patch`。

## 应用方式

```bash
cd AstrBot
git apply ../patches/astrbot/2026-11-10-astrbot-update-check-guard.patch
```

不熟 git 的话，用 `patch -p1 < xxx.patch` 也可以。

## 许可

补丁是对 AGPL 组件的修改，**本身仍属 AGPL 衍生作品**，随本仓库以 AGPL-3.0 提供；
不要把它并入本仓库的 MIT 部分（`scripts/`、`tools/`）。

## 清单（按需补充）

| 日期 | 组件 | 主题 | 作用 |
|---|---|---|---|
| — | — | — | 待录入 |
