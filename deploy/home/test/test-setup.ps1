# Rehearses SETUP-NEW-SERVER on a clean Windows machine: Docker is played by fake-docker.py, everything else is real
# (Windows PowerShell 5.1, git, curl, the compose files, power settings, the scheduled task).
# Used by .github/workflows/home-server.yml. Changes power settings and adds a scheduled task: not for your own laptop.
$ErrorActionPreference = "Stop"
$Here = $PSScriptRoot; $Stack = Split-Path $Here; $Source = (Resolve-Path (Join-Path $Stack "..\..")).Path
$T = Join-Path $env:RUNNER_TEMP "yb"; $bin = Join-Path $T "bin"; $installed = Join-Path $T "installed"
foreach ($d in $bin, $installed, "$T\home", "$T\local\Programs\DockerDesktop", "$T\OneDrive", "$T\fake") { New-Item -ItemType Directory -Force $d | Out-Null }

function Check($what, $ok) { if ($ok) { Write-Host "PASS  $what" -ForegroundColor Green } else { throw "FAILED: $what" } }
foreach ($f in "SETUP-NEW-SERVER.ps1", "BACKUP-LIGHT.ps1") {
  $err = $null
  [Management.Automation.Language.Parser]::ParseFile((Join-Path $Stack $f), [ref]$null, [ref]$err) | Out-Null
  Check "$f is valid for Windows PowerShell $($PSVersionTable.PSVersion)" ($err.Count -eq 0)
}

# A laptop without Docker and WSL: the machine's own Docker is put aside (only its Compose is used, to check the settings files),
# "winget install" brings the stand-in Docker, and "wsl --version" says what a normal laptop would say.
$real = @(Get-Command docker -All -CommandType Application | Select-Object -ExpandProperty Source)
foreach ($d in $real) { Rename-Item $d "docker-aside.exe" }
$env:FAKE_REAL_DOCKER = Join-Path (Split-Path $real[0]) "docker-aside.exe"
Set-Content "$T\docker.cmd" "@python ""$Here\fake-docker.py"" %*"
Set-Content "$bin\winget.cmd" "@echo winget %*>>""$T\fake\winget-log.txt""", "@copy /y ""$T\docker.cmd"" ""$installed"" >nul"
Set-Content "$bin\wsl.cmd" "@if not exist ""$T\fake\wsl"" exit /b 1", "@echo WSL version: 2.6.1.0"
Copy-Item "$env:SystemRoot\System32\hostname.exe" "$T\local\Programs\DockerDesktop\Docker Desktop.exe"
$env:Path = "$bin;$installed;$env:Path"
$env:USERPROFILE = "$T\home"; $env:LOCALAPPDATA = "$T\local"; $env:APPDATA = "$T\roaming"; $env:OneDrive = "$T\OneDrive"
$env:FAKE_DIR = "$T\fake"; $env:FAKE_PORT = "18099"
$repo = "$T\home\YOUTUBE-BUDDY"; $url = "http://127.0.0.1:18099"

# the launcher gets the script from GitHub's website; here from this checkout, so that this very version is tested
$bat = "$T\SETUP-NEW-SERVER.bat"
$text = [IO.File]::ReadAllText((Join-Path $Stack "SETUP-NEW-SERVER.bat"))
$web = "https://raw.githubusercontent.com/kopanathi642/YOUTUBE-BUDDY/main/deploy/home/SETUP-NEW-SERVER.ps1"
Check "the launcher fetches the setup from your GitHub" ($text.Contains($web))
[IO.File]::WriteAllText($bat, $text.Replace($web, "file:///" + (Join-Path $Stack "SETUP-NEW-SERVER.ps1").Replace("\", "/")))
function Setup([int]$expect, $name) {
  Write-Host ""; Write-Host "################ $name" -ForegroundColor Magenta
  $global:LASTEXITCODE = 0
  $script:Out = (cmd /c "call ""$bat"" -Yes -RepoUrl ""$Source"" -Local $url -Site $url -WaitMinutes 1 <nul 2>&1" | ForEach-Object { Write-Host $_; $_ }) -join "`n"
  Check "$name ends with code $expect" ($LASTEXITCODE -eq $expect)
}

Setup 11 "New laptop without WSL 2"                     # (really runs: wsl --install --no-distribution)
Check "it asks for a restart" ($Out -match "RESTART NEEDED: WSL 2 was installed")
New-Item "$T\fake\wsl" | Out-Null                       # after the restart WSL is there
$env:FAKE_STARTUP = "3"      # Docker needs a moment to start; the first image build fails once
Setup 0 "New laptop after the restart"
Check "it installed Docker Desktop, and only that" ((Get-Content "$T\fake\winget-log.txt") -eq "winget install --id Docker.DockerDesktop -e --source winget")
$s = "$repo\deploy\home"
$log = Get-Content "$T\fake\docker-log.txt"
$envText = [IO.File]::ReadAllText("$s\.env")
$tunnel = ([IO.File]::ReadAllText("$s\cloudflared\tunnel.json") | ConvertFrom-Json).TunnelID
Check "it waited for Docker to start" (@($log | Where-Object { $_ -eq "ps" }).Count -ge 4)
Check "it tried the failed build again" (@($log | Where-Object { $_ -eq "compose build web" }).Count -eq 2)
Check "both addresses point to the new tunnel" (($log -contains "compose run --rm --no-deps -T tunnel tunnel route dns -f $tunnel youtubebuddy.com") -and ($log -contains "compose run --rm --no-deps -T tunnel tunnel route dns -f $tunnel www.youtubebuddy.com"))
Check "the old connection is deleted before the new one is made" ([array]::IndexOf($log, "compose run --rm --no-deps -T tunnel tunnel delete -f youtubebuddy") -lt [array]::IndexOf($log, ($log -like "*tunnel create*")[0]))
Check "it showed the Cloudflare link" ($Out -match "copy this link into it: https://dash\.cloudflare\.com/argotunnel\?\S+")
Check "no odd error text on screen" ($Out -notmatch "RemoteException|NativeCommandError")
Check "the Cloudflare sign-in file is gone, the tunnel's own key stays" (-not (Test-Path "$s\cloudflared\cert.pem") -and (Test-Path "$s\cloudflared\tunnel.json"))
Check "light mode is on, exactly once" ([regex]::Matches($envText, "(?m)^COMPOSE_FILE=compose\.yaml:compose\.light\.yaml\r?$").Count -eq 1)
foreach ($secret in ([regex]::Matches($envText, "(?m)^(?:POSTGRES_PASSWORD|S3_SECRET_ACCESS_KEY|TOKEN_ENCRYPTION_KEY)=(\S+)"))) {
  Check "no password on screen or in the log file" (-not $Out.Contains($secret.Groups[1].Value) -and -not (Get-Content "$T\home\YB-setup-log.txt" -Raw).Contains($secret.Groups[1].Value))
}
Check "Docker's limits are set" ((Get-Content "$T\home\.wslconfig" -Raw) -match "\[wsl2\]\s+memory=\dGB\s+processors=\d+\s+swap=4GB")
Check "Docker starts when you sign in" (Test-Path "$T\roaming\Microsoft\Windows\Start Menu\Programs\Startup\Docker Desktop.lnk")
Check "one copy of the database is in OneDrive" (@(Get-ChildItem "$T\OneDrive\YouTube Buddy backups\db-*.dump").Count -eq 1)
$task = Get-ScheduledTask -TaskName "YouTube Buddy nightly copy"
Check "the nightly copy is planned" ($task.Actions[0].Arguments -like "*-File ""$s\BACKUP-LIGHT.ps1""")
Start-ScheduledTask -TaskName "YouTube Buddy nightly copy"      # (its own window has no stand-in Docker: only proves Windows can start it)

$wsl = Get-Content "$T\home\.wslconfig" -Raw
Setup 0 "Running it again (this is also how the site is updated)"
Check "passwords are kept" ([IO.File]::ReadAllText("$s\.env") -eq $envText)
Check "the tunnel is kept" (([IO.File]::ReadAllText("$s\cloudflared\tunnel.json") | ConvertFrom-Json).TunnelID -eq $tunnel)
Check "your own Docker limits are kept" ((Get-Content "$T\home\.wslconfig" -Raw) -eq $wsl)
Check "one Cloudflare sign-in was enough" (@((Get-Content "$T\fake\docker-log.txt") -like "*tunnel login").Count -eq 1)
Check "nothing was installed again" (@(Get-Content "$T\fake\winget-log.txt").Count -eq 1)

Move-Item "$s\.env" "$T\env-aside"
Setup 10 "Passwords file lost while the database exists"
Check "it makes no new passwords for an old database" (-not (Test-Path "$s\.env"))
Move-Item "$T\env-aside" "$s\.env"

Add-Content "$s\compose.light.yaml" "`n  broken: ["
Setup 10 "A settings file Docker can't read"
git -C $repo checkout -q -- .

Write-Host ""; Write-Host "################ Nightly copies" -ForegroundColor Magenta
$dir = "$T\copies"
foreach ($i in 1..4) { powershell -NoProfile -ExecutionPolicy Bypass -File "$s\BACKUP-LIGHT.ps1" -Dest $dir -Keep 3; Start-Sleep -Milliseconds 1100 }
Check "only the newest 3 copies stay" (@(Get-ChildItem "$dir\db-*.dump").Count -eq 3)
$env:FAKE_DUMP = "1500"
foreach ($i in 1..4) { powershell -NoProfile -ExecutionPolicy Bypass -File "$s\BACKUP-LIGHT.ps1" -Dest $dir -Keep 3; Start-Sleep -Milliseconds 1100 }
Check "small copies never push out the big ones" (@(Get-ChildItem "$dir\db-*.dump" | Where-Object { $_.Length -eq 5000 }).Count -eq 3)

$bad = Get-Content "$T\fake\docker-log.txt" | Where-Object { $_ -match "volume (rm|prune)|down|system prune| -v( |$)" }
Check "it never deletes data" (-not $bad)
Write-Host ""; Write-Host "SETUP REHEARSAL PASSED" -ForegroundColor Green
