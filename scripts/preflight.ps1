# 提交前自检（红线检查）
# 用法（本机未装 pwsh，用 Windows PowerShell；执行策略受限时加 -ExecutionPolicy Bypass）：
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\preflight.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\preflight.ps1 -Verbose
# 说明：不依赖 git，直接遍历工作区并按 .gitignore 的意图排除；
#       敏感词表放在 scripts/blocklist.local.txt（已被 .gitignore 忽略，不进仓库）。
#       本文件必须保存为 UTF-8 with BOM，否则 Windows PowerShell 5.1 会按 GBK 读成乱码。

[CmdletBinding()]
param(
    [string]$RepoRoot,
    [long]$MaxBytes = 20MB
)

$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    $here = $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($here)) { $here = Split-Path -Parent $MyInvocation.MyCommand.Path }
    $RepoRoot = Split-Path -Parent $here
}

$fail = 0
$warn = 0
$hits = 0

function Fail($msg) { $script:fail++; Write-Host "  [FAIL] $msg" -ForegroundColor Red }
function Warn($msg) { $script:warn++; Write-Host "  [WARN] $msg" -ForegroundColor Yellow }
function Hit($msg)  { $script:hits++; Write-Host "  [HIT ] $msg" -ForegroundColor Magenta }

Write-Host "== preflight: $RepoRoot" -ForegroundColor Cyan

# ---------- 1. 排除目录（与 .gitignore 对应） ----------
# 只列「仓库里不该出现」的通用目录名；不要放 AstrBot / SnowLuma 这类字样——
# PowerShell 的 -contains 大小写不敏感，会把 patches/astrbot/ 一起漏掉（踩过）。
$skipDirs = @('.git','data','plugin_data','logs','node_modules','__pycache__','.venv','venv',
              'runtime','downloads','backup','tmp','uv','installer-peek')

$files = Get-ChildItem -LiteralPath $RepoRoot -Recurse -File -Force -ErrorAction SilentlyContinue |
    Where-Object {
        $rel = $_.FullName.Substring($RepoRoot.Length).TrimStart('\','/')
        $parts = $rel -split '[\\/]'
        -not ($parts | Where-Object { $skipDirs -contains $_ }) -and
        $_.Name -notlike '*.local.txt' -and
        $_.Name -notlike '*.local.json'
    }

# ---------- 2. 禁用扩展名 ----------
$bannedExt = @('.db','.db-shm','.db-wal','.sqlite3','.sqlite','.pth','.pt','.ckpt','.onnx',
               '.safetensors','.bin','.wav','.mp3','.flac','.mp4','.zip','.7z','.rar','.whl',
               '.exe','.msi','.dll','.node','.so','.dylib','.pyc')

foreach ($f in $files) {
    $rel = $f.FullName.Substring($RepoRoot.Length).TrimStart('\','/')
    if ($bannedExt -contains $f.Extension.ToLower()) {
        # 文档里允许放说明性图片
        $isDocImage = $f.Extension.ToLower() -in @('.png','.jpg','.jpeg','.gif','.webp') -and $rel -like 'docs*'
        if (-not $isDocImage) { Fail "禁用类型文件: $rel" }
    }
    if ($f.Length -gt $MaxBytes) { Fail ("超过体积上限 {0:N1} MB: {1}" -f ($f.Length/1MB), $rel) }
}

# ---------- 3. 文本内容扫描 ----------
$textExt = @('.md','.txt','.ps1','.json','.bat','.cmd','.yml','.yaml','.py','.js','.example','.patch','.diff')
# 已知安全的长数字（代码页、端口上限、常见分片大小等），避免误报
$safeNumbers = @('65001','65535','32767','32768','16384','8192','4096','2048','1024','1048576','10054')
$patterns = @(
    @{ name = '疑似 API Key (sk-)';      re = 'sk-[A-Za-z0-9_\-]{16,}' },
    @{ name = '疑似口令/密钥赋值';        re = '(?i)(api[_-]?key|secret|token|password|passwd|pwd)\s*[:=]\s*["'']?[A-Za-z0-9_\-\.@#\$%]{8,}' },
    @{ name = '绝对路径（含盘符）';        re = '[A-Za-z]:\\' },
    @{ name = '可疑长数字（QQ/群号）';     re = '(?<!\d)[1-9]\d{4,11}(?!\d)' }
)

$blocklist = @()
$blPath = Join-Path $RepoRoot 'scripts\blocklist.local.txt'
if (Test-Path -LiteralPath $blPath) {
    $blocklist = Get-Content -LiteralPath $blPath -Encoding UTF8 |
        Where-Object { $_.Trim() -ne '' -and -not $_.TrimStart().StartsWith('#') } |
        ForEach-Object { $_.Trim() }
} else {
    Warn "未找到 scripts/blocklist.local.txt —— 敏感词检查将只用通用规则"
}

foreach ($f in $files) {
    if ($textExt -notcontains $f.Extension.ToLower()) { continue }
    $rel = $f.FullName.Substring($RepoRoot.Length).TrimStart('\','/')
    $raw = Get-Content -LiteralPath $f.FullName -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
    if ($null -eq $raw) { continue }
    $lines = $raw -split "`r?`n"
    # 补丁文件的头部元数据（git 模式号、blob 哈希）不是内容，跳过，免得误报
    $isDiff = $f.Extension.ToLower() -in @('.patch','.diff')

    for ($i = 0; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if ($isDiff -and $line -match '^(diff --git |index |new file mode |deleted file mode |old mode |new mode |similarity index |rename )') { continue }
        foreach ($p in $patterns) {
            $m = [regex]::Match($line, $p.re)
            if ($m.Success) {
                $val = $m.Value.Trim()
                if ($safeNumbers -contains $val) { continue }
                Hit ("{0}:{1}  {2} -> {3}" -f $rel, ($i+1), $p.name, $val)
            }
        }
        foreach ($term in $blocklist) {
            if ($line.IndexOf($term, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                Hit ("{0}:{1}  敏感词[{2}]" -f $rel, ($i+1), $term)
            }
        }
    }
}

# ---------- 4. 结构检查 ----------
foreach ($need in @('README.md','.gitignore','docs\04-licensing.md')) {
    if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot $need))) { Warn "缺少必需文件: $need" }
}

# ---------- 5. 结论 ----------
Write-Host ""
Write-Host ("扫描文件 {0} 个；FAIL={1} HIT={2} WARN={3}" -f $files.Count, $fail, $hits, $warn)
if ($fail -gt 0 -or $hits -gt 0) {
    Write-Host "结论：不通过。修完上面每一条再提交。" -ForegroundColor Red
    exit 1
}
Write-Host "结论：通过（WARN 不代表安全，仍建议人工过一遍）。" -ForegroundColor Green
exit 0
