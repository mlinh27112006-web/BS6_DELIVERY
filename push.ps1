# Day phan cua Linh len GitHub. Chay trong thu muc nay:  .\push.ps1 -RepoUrl <link-repo>
param([Parameter(Mandatory=$true)][string]$RepoUrl)
$ErrorActionPreference = 'Stop'
$src = $PSScriptRoot
$branch = 'main'
$work = Join-Path $env:TEMP ('bs6_push_' + [guid]::NewGuid().ToString('N').Substring(0,8))
$files = @(
  '.env.example',
  '.github/workflows/ci.yml',
  '.gitignore',
  '.vscode/extensions.json',
  '.vscode/launch.json',
  'SPX_SIMULATOR_GUIDE.md',
  'app/__init__.py',
  'app/db.py',
  'app/security.py',
  'app/services/__init__.py',
  'app/services/accounts.py',
  'app/services/common.py',
  'app/views_api.py',
  'app/web_helpers.py',
  'docs/HUONG_DAN_CAI_DAT.md',
  'manage.py',
  'requirements.txt',
  'run.py',
  'run_demo.py',
  'scripts/pg_check.py',
  'spx_sim/.env.example',
  'spx_sim/README.md',
  'spx_sim/server.py',
  'spx_sim/templates/index.html',
  'sql/pg/01_stub.sql',
  'sql/pg/02_schema.sql',
  'sql/pg/03_seed.sql',
  'sql/pg/04_demo_extra.sql',
  'tests/__init__.py',
  'tests/base.py',
  'tests/test_spx_sim.py'
)
foreach ($f in $files) { if (-not (Test-Path (Join-Path $src $f))) { throw "Thieu file: $f (hay giai nen day du zip)" } }
git clone $RepoUrl $work
if ($LASTEXITCODE -ne 0) { throw 'Clone that bai, kiem tra link repo va quyen truy cap.' }
Set-Location $work
git checkout -B main
foreach ($f in $files) {
  $d = Split-Path $f -Parent
  if ($d) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
  Copy-Item (Join-Path $src $f) $f -Force
}
git add -- $files
git status --short
git commit -m "Khung du an, CSDL PostgreSQL, tich hop SPX gia lap"
git push -u origin $branch
Write-Host ''
Write-Host 'Da day xong nhanh' $branch '. Linh la nguoi day dau tien len main.'
Write-Host 'Thu muc tam co the xoa:' $work
