# 文档脱敏：把「带真实信息的文件」转成可入库的副本
# 用法（本机未装 pwsh，用 Windows PowerShell；执行策略受限时加 -ExecutionPolicy Bypass）：
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\redact.ps1 -Source <文件> -Destination .\docs\journal\
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\redact.ps1 -Source <目录> -Destination <目录> -DryRun
# 原则：
#   1) 永远不修改源文件，只写副本；
#   2) 映射表放 scripts/redact-map.local.json（被 .gitignore 忽略，不进仓库）；
#   3) 副本落地后，仍要用 scripts/preflight.ps1 复核一遍。
#   4) 本文件必须保存为 UTF-8 with BOM。

[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Destination,
    [string]$MapFile,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$script:count = 0

if ([string]::IsNullOrWhiteSpace($MapFile)) {
    $here = $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($here)) { $here = Split-Path -Parent $MyInvocation.MyCommand.Path }
    $MapFile = Join-Path $here 'redact-map.local.json'
}

# ---------- 映射表 ----------
$map = @{ numbers = @{}; paths = @{}; terms = @{}; keys = @{} }
if (Test-Path -LiteralPath $MapFile) {
    $loaded = Get-Content -LiteralPath $MapFile -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($k in @('numbers','paths','terms','keys')) {
        if ($loaded.PSObject.Properties.Name -contains $k) {
            $h = @{}
            $loaded.$k.PSObject.Properties | ForEach-Object { $h[$_.Name] = $_.Value }
            $map[$k] = $h
        }
    }
} else {
    Write-Host "未找到映射表，将只用通用规则：$MapFile" -ForegroundColor Yellow
}

function Redact-Text([string]$text, [string]$where) {
    # 1) 显式映射（长的先替换，避免子串误伤）
    foreach ($bucket in @('paths','keys','numbers','terms')) {
        foreach ($pair in ($map[$bucket].GetEnumerator() | Sort-Object { $_.Key.Length } -Descending)) {
            if ($text.IndexOf($pair.Key, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                $n = ([regex]::Matches($text, [regex]::Escape($pair.Key), 'IgnoreCase')).Count
                $text = [regex]::Replace($text, [regex]::Escape($pair.Key), $pair.Value, 'IgnoreCase')
                $script:count += $n
                Write-Verbose "$where  替换 $bucket '$($pair.Key)' x$n"
            }
        }
    }
    # 2) 通用规则兜底
    $rules = @(
        @{ re = 'sk-[A-Za-z0-9_\-]{16,}';                       to = '${LLM_API_KEY}' },
        @{ re = '(?<!\d)[1-9]\d{7,11}(?!\d)';                    to = '[NUMBER]' },
        @{ re = '[A-Za-z]:\\[^\\\s"'']*';                        to = '%DEPLOY_ROOT%' },
        @{ re = '(?i)(password|passwd|pwd)\s*[:=]\s*["'']?[^\s"'',]{6,}'; to = 'password=${PASSWORD}' }
    )
    foreach ($r in $rules) {
        $n = ([regex]::Matches($text, $r.re)).Count
        if ($n -gt 0) {
            $text = [regex]::Replace($text, $r.re, $r.to)
            $script:count += $n
            Write-Verbose "$where  通用规则 $($r.re) x$n"
        }
    }
    return $text
}

# ---------- 处理 ----------
if (Test-Path -LiteralPath $Source -PathType Container) {
    $srcBase = (Resolve-Path -LiteralPath $Source).Path
    if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $Destination | Out-Null }
    foreach ($f in Get-ChildItem -LiteralPath $srcBase -Recurse -File) {
        $rel = $f.FullName.Substring($srcBase.Length).TrimStart('\','/')
        $text = Get-Content -LiteralPath $f.FullName -Raw -Encoding UTF8
        $out = Redact-Text $text $rel
        if (-not $DryRun) {
            $target = Join-Path $Destination $rel
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Set-Content -LiteralPath $target -Value $out -Encoding UTF8 -NoNewline
        }
        Write-Host "  $rel"
    }
} else {
    $text = Get-Content -LiteralPath $Source -Raw -Encoding UTF8
    $out = Redact-Text $text (Split-Path -Leaf $Source)
    if (-not $DryRun) {
        New-Item -ItemType Directory -Force -Path $Destination | Out-Null
        $target = Join-Path $Destination (Split-Path -Leaf $Source)
        Set-Content -LiteralPath $target -Value $out -Encoding UTF8 -NoNewline
        Write-Host "  -> $target"
    }
}

Write-Host ""
Write-Host "替换次数合计：$script:count"
Write-Host "提醒：脱敏 ≠ 合规。含对话原文、人设、群聊内容的文件，即使号码被替换也不应入库。" -ForegroundColor Yellow
Write-Host "下一步：pwsh -NoProfile -File .\scripts\preflight.ps1" -ForegroundColor Cyan
