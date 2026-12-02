$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}

docker compose up -d
if ($LASTEXITCODE -ne 0) { throw "Zammad 容器启动失败" }

docker compose wait zammad-init
if ($LASTEXITCODE -ne 0) { throw "Zammad 数据库初始化或翻译同步失败" }

$deadline = (Get-Date).AddMinutes(5)
$ready = $false
while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:18080" -UseBasicParsing -TimeoutSec 10
        if ($response.StatusCode -eq 200) {
            $ready = $true
            break
        }
    }
    catch {
        Start-Sleep -Seconds 5
    }
}
if (-not $ready) { throw "Zammad 在 5 分钟内未就绪，请执行 docker compose logs zammad-railsserver 排查" }

docker compose cp "config/auto_wizard.json" "zammad-railsserver:/opt/zammad/tmp/auto_wizard.json"
if ($LASTEXITCODE -ne 0) { throw "初始化配置复制失败" }

$initialized = docker compose exec -T zammad-railsserver rails runner "print User.exists?(email: 'info@zammad.org')" 2>&1 |
    Select-String -Pattern "^(true|false)$" | Select-Object -Last 1
if ($initialized.Matches.Value -ne "true") {
    docker compose exec --env=AUTOWIZARD_RELATIVE_PATH=tmp/auto_wizard.json zammad-railsserver bundle exec rake zammad:setup:auto_wizard
    if ($LASTEXITCODE -ne 0) { throw "Zammad 初始化失败" }
}

$ruby = @"
admin = User.find_by!(email: 'info@zammad.org')
token = Token.find_or_initialize_by(name: 'qa-automation')
token.assign_attributes(action: 'api', persistent: true, user_id: admin.id, preferences: { permission: ['admin', 'ticket.agent'] })
token.save!
puts token.token
"@
$tokenLine = docker compose exec -T zammad-railsserver rails runner $ruby 2>&1 |
    Select-String -Pattern "^[A-Za-z0-9_-]{40,}$" | Select-Object -Last 1
if (-not $tokenLine) { throw "未获取到 API Token" }

$token = $tokenLine.Matches.Value
$envContent = Get-Content ".env" -Raw
$envContent = $envContent -replace "(?m)^ZAMMAD_ADMIN_TOKEN=.*$", "ZAMMAD_ADMIN_TOKEN=$token"
Set-Content -Path ".env" -Value $envContent -Encoding utf8 -NoNewline

Write-Host "环境就绪：http://localhost:18080，API Token 已写入 .env"
