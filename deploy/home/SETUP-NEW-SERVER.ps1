# SETUP-NEW-SERVER.ps1 - bring youtubebuddy.com online from a Windows 10/11 laptop, in light mode.
#
# Every step is skipped when it is already done, so it is safe to run again at any time (also to update the site):
#   1. checks the laptop: Windows version, memory, free disk, virtualization
#   2. installs only what is missing: Git, WSL 2, Docker Desktop (official packages; you accept their terms yourself)
#   3. limits how much memory and processor Docker may take (.wslconfig, only if you don't have one yet)
#   4. starts Docker
#   5. gets the app from GitHub into C:\Users\<you>\YOUTUBE-BUDDY
#   6. creates new random passwords in deploy\home\.env (an existing .env is always kept) and switches light mode on
#   7. connects youtubebuddy.com to this laptop with a new Cloudflare Tunnel (you sign in to Cloudflare yourself)
#   8. builds and starts the site, and checks that it answers
#   9. keeps it online: starts Docker when you sign in; asks before changing sleep settings or making nightly copies
# It never deletes a database, uploads or .env, never shows a password, and never turns on automatic Windows sign-in.
#
# Start it with the line in README.md ("The easy way"). It then puts a "YouTube Buddy setup" button on the Desktop that gets the
# newest version of this file and runs it: to continue after a restart, and to update the site later.
# (A line to paste, not a file to download: Windows' Smart App Control refuses downloaded .bat and .ps1 files.)
# Needs Windows PowerShell 5.1 (built into Windows). Plain ASCII on purpose: 5.1 misreads other characters.

param(
  [string]$Repo = (Join-Path $env:USERPROFILE "YOUTUBE-BUDDY"),
  [string]$RepoUrl = "https://github.com/kopanathi642/YOUTUBE-BUDDY.git",
  [string]$Site = "https://youtubebuddy.com",
  [string]$Local = "http://127.0.0.1:8000",
  [int]$WaitMinutes = 10,
  [switch]$Yes            # automatic test only: answers yes to every question and never waits for a key
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
# api.github.com, not raw.githubusercontent.com: some Indian internet providers block the second one
$Self = "irm https://api.github.com/repos/kopanathi642/YOUTUBE-BUDDY/contents/deploy/home/SETUP-NEW-SERVER.ps1 -Headers @{Accept='application/vnd.github.raw'}"
$Again = "paste the same line again"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try { Start-Transcript -Path (Join-Path $env:USERPROFILE "YB-setup-log.txt") -Append | Out-Null } catch { }

# ---------------------------------------------------------------- small helpers
# Exit codes: 0 done, 10 stopped with a message, 11 restart needed. Anything else: the Desktop button says it didn't work.
function Head($n, $t) { Write-Host ""; Write-Host "== $n/9  $t" -ForegroundColor Cyan }
function Good($t) { Write-Host "   OK    $t" -ForegroundColor Green }
function Info($t) { Write-Host "   $t" }
function Note($t) { Write-Host "   NOTE  $t" -ForegroundColor Yellow }
function Finish([int]$code) {
  try { Stop-Transcript | Out-Null } catch { }
  if (-not $Yes) { Write-Host ""; Read-Host "Press Enter to close this window" | Out-Null }
  exit $code
}
function StopHere($why) {
  Write-Host ""; Write-Host "STOPPED: $why" -ForegroundColor Red
  Write-Host "Nothing is lost. Fix this, then ${Again}: it continues where it stopped."
  Write-Host "Stuck? Send Claude a photo of this window."
  Finish 10
}
function RestartFirst($why) {
  Write-Host ""; Write-Host "RESTART NEEDED: $why" -ForegroundColor Yellow
  Write-Host "Restart the laptop, sign in, then ${Again}: it continues where it stopped."
  Finish 11
}
function Ask($question) {
  if ($Yes) { Write-Host "   $question  [Y/N] Y"; return $true }
  do { $a = Read-Host "   $question  [Y/N]" } until ($a -match '^\s*[YyNn]')
  return ($a -match '^\s*[Yy]')
}
function Have($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }
# Runs a command silently and says whether it worked. Goes through cmd because PowerShell 5.1 turns redirected
# error text of normal programs into a crash.
function Quiet([string]$line) { cmd /c "$line >nul 2>nul <nul"; return ($LASTEXITCODE -eq 0) }
function RefreshPath {
  $now = $env:Path -split ';'
  foreach ($p in (([Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")) -split ';')) {
    if ($p -and $now -notcontains $p) { $env:Path += ";$p"; $now += $p }
  }
}
function WaitFor([int]$seconds, [scriptblock]$test) {
  $end = (Get-Date).AddSeconds($seconds)
  while ($true) {
    if (& $test) { Write-Host ""; return $true }
    if ((Get-Date) -ge $end) { Write-Host ""; return $false }
    Write-Host "." -NoNewline; Start-Sleep -Seconds 5
  }
}
function Answers($url) { try { return ((Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 8).StatusCode -eq 200) } catch { return $false } }
function DockerExe {
  foreach ($p in "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe", "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe") {
    if (Test-Path $p) { return $p }
  }
}
function WslVersion {   # the version of WSL, or nothing when it isn't installed
  $env:WSL_UTF8 = "1"
  $t = (cmd /c "wsl --version 2>nul <nul" | Out-String) -replace "`0", ""
  if ($LASTEXITCODE -eq 0 -and $t -match '(\d+\.\d+\.\d+)') { return [version]$Matches[1] }
}
function SaveButton {
  $desktop = [Environment]::GetFolderPath("Desktop")
  if (-not $desktop) { $desktop = Join-Path $env:USERPROFILE "Desktop"; New-Item -ItemType Directory -Force -Path $desktop | Out-Null }
  $lines = "@echo off", "title YouTube Buddy setup", "echo Getting the newest setup from GitHub...",
           "powershell -NoProfile -ExecutionPolicy Bypass -Command ""& ([scriptblock]::Create(($Self))) %*""",
           "set CODE=%ERRORLEVEL%",
           "if %CODE%==0 exit /b 0", "if %CODE%==10 exit /b 10", "if %CODE%==11 exit /b 11",
           "echo.", "echo It could not start. Check your internet, then double-click this again.", "pause", "exit /b %CODE%", ""
  [IO.File]::WriteAllText((Join-Path $desktop "YouTube Buddy setup.bat"), ($lines -join "`r`n"))
}
function Install($label, $id, $page) {
  if (-not (Have "winget")) { StopHere "$label is missing. Install it from $page , then run this again." }
  Info "Installing $label. If it shows terms, read them and type Y to accept. If Windows asks for permission, click Yes."
  winget install --id $id -e --source winget
  RefreshPath
}

try {
  Write-Host "YouTube Buddy - new server setup (light mode)" -ForegroundColor White

  # -------------------------------------------------------------- 1
  Head 1 "Checking this laptop"
  RefreshPath
  $cs = Get-CimInstance Win32_ComputerSystem
  $os = Get-CimInstance Win32_OperatingSystem
  $build = [int]$os.BuildNumber
  $ram = [math]::Round($cs.TotalPhysicalMemory / 1GB)
  $drive = $env:SystemDrive.Substring(0, 1)
  $free = [math]::Round((Get-PSDrive $drive).Free / 1GB)
  Info ("{0} | {1} (build {2}) | {3} GB memory | {4} GB free on {5}:" -f "$($cs.Model)".Trim(), $os.Caption, $build, $ram, $free, $drive)
  if (-not (Have "docker")) {
    if ($build -lt 19045 -or ($build -ge 22000 -and $build -lt 22631)) {
      StopHere "This Windows is too old for Docker. Open Settings > Windows Update, install everything, restart, then run this again."
    }
    if ($free -lt 20) { StopHere "Only $free GB is free on ${drive}: and the server needs 20 GB. Delete or move some big files first." }
    if (-not ($cs.HypervisorPresent -or @(Get-CimInstance Win32_Processor)[0].VirtualizationFirmwareEnabled)) {
      StopHere "Virtualization is switched off in this laptop. Restart it and keep pressing F10 (HP), open Configuration, set 'Virtualization Technology' to Enabled, press F10 to save, then run this again."
    }
  }
  if ($ram -lt 8) { Note "Docker recommends 8 GB of memory; this laptop has $ram GB, so it may be slow." }
  Good "this laptop can run the server"
  try {
    SaveButton
    $Again = "double-click 'YouTube Buddy setup' on your Desktop"
    Good "there is now a 'YouTube Buddy setup' button on your Desktop: use it to continue, or to update the site later"
  }
  catch { Note "The Desktop button could not be saved. To continue or update later, paste the same line again." }

  # -------------------------------------------------------------- 2
  Head 2 "Programs (installs only what is missing)"
  if (-not (Have "git")) { Install "Git" "Git.Git" "https://git-scm.com/download/win" }
  if (-not (Have "git")) { RestartFirst "Git was installed, but Windows doesn't see it yet." }
  Good "Git"
  if (-not (Have "docker")) {
    $wsl = WslVersion
    if (-not $wsl) {
      $tried = Join-Path $env:LOCALAPPDATA "yb-setup-wsl-tried.txt"
      if (Test-Path $tried) {
        Remove-Item $tried
        StopHere "Windows' Linux part (WSL 2) still isn't ready. Right-click the Start button, open Terminal (Admin), type:  wsl --install --no-distribution   press Enter, restart, then run this again."
      }
      Info "Docker needs Windows' Linux part (WSL 2). Windows asks for permission: click Yes, then wait."
      try { Start-Process wsl.exe -ArgumentList "--install", "--no-distribution" -Verb RunAs -Wait }
      catch { StopHere "Windows needs your permission to install WSL 2. Run this again and click Yes." }
      Set-Content -Path $tried -Value (Get-Date)
      RestartFirst "WSL 2 was installed."
    }
    if ($wsl -lt [version]"2.1.5") { Info "Updating WSL..."; wsl --update }
    Good "WSL $wsl"
    Install "Docker Desktop" "Docker.DockerDesktop" "https://www.docker.com/products/docker-desktop/"
    if (-not (Have "docker")) { RestartFirst "Docker Desktop was installed, but Windows doesn't see it yet." }
  }
  Good "Docker Desktop"

  # -------------------------------------------------------------- 3
  Head 3 "Light mode: how much Docker may use"
  $wslCfg = Join-Path $env:USERPROFILE ".wslconfig"
  if (Test-Path $wslCfg) { Good "kept your own limits ($wslCfg)" }
  else {
    $mem = if ($ram -ge 15) { 6 } else { 4 }
    $cpu = [math]::Max(2, [math]::Floor([Environment]::ProcessorCount / 2))
    $lines = "# YouTube Buddy light mode: the most memory and processors Docker may take. Unused memory goes back to Windows.",
             "[wsl2]", "memory=${mem}GB", "processors=$cpu", "swap=4GB", ""
    [IO.File]::WriteAllText($wslCfg, ($lines -join "`r`n"))
    Good "at most $mem GB of memory and $cpu of $([Environment]::ProcessorCount) processors"
    if (Quiet "docker ps") { Note "Docker was already running: the limit starts after the next restart of the laptop." }
  }

  # -------------------------------------------------------------- 4
  Head 4 "Starting Docker"
  if (-not (Quiet "docker ps")) {
    $exe = DockerExe
    if (-not $exe) { StopHere "Open Docker Desktop from the Start menu, wait until it says 'Engine running', then run this again." }
    Start-Process $exe
    Info "Docker Desktop is opening. The first time takes a few minutes."
    Info "If it shows its terms, read them and click Accept. You can skip its sign-in and its questions."
    if (-not (WaitFor ($WaitMinutes * 60) { Quiet "docker ps" })) { RestartFirst "Docker did not start within $WaitMinutes minutes." }
  }
  Good "Docker is running"

  # -------------------------------------------------------------- 5
  Head 5 "Getting the app from GitHub"
  if (Test-Path (Join-Path $Repo ".git")) {
    git -C $Repo pull --ff-only origin main
    if ($LASTEXITCODE) {
      Note "Trying again, with files that were changed by hand put aside (git keeps them: 'git stash list')."
      git -C $Repo -c user.name=setup -c user.email=setup@localhost stash push -m "put aside by YouTube Buddy setup"
      git -C $Repo pull --ff-only origin main
    }
    if ($LASTEXITCODE) { StopHere "Could not get the newest version from GitHub (see the text above). Check the internet, then run this again." }
  }
  elseif ((Test-Path $Repo) -and (Get-ChildItem $Repo -Force | Select-Object -First 1)) {
    StopHere "The folder $Repo exists but is not a copy from GitHub. Rename it, then run this again."
  }
  else {
    git clone $RepoUrl $Repo
    if ($LASTEXITCODE) { StopHere "Could not download the app from GitHub. Check the internet, then run this again." }
  }
  $Stack = Join-Path $Repo "deploy\home"
  Set-Location $Stack
  Good "newest version in $Repo"

  # -------------------------------------------------------------- 6
  Head 6 "Passwords and light mode"
  $EnvFile = Join-Path $Stack ".env"
  if (Test-Path $EnvFile) { Good "kept your existing passwords (.env)" }
  else {
    if (Quiet "docker volume inspect youtubebuddy_pgdata") {
      StopHere "This laptop already has a YouTube Buddy database, but its passwords (deploy\home\.env) are missing. Put that file back, or ask Claude. New passwords could not open the old database."
    }
    Info "Making new random passwords. Yellow warnings about blank settings are normal here."
    docker compose run --rm -T setup
    if ($LASTEXITCODE -or -not (Test-Path $EnvFile)) { StopHere "Could not create the passwords file. If the text above says 'no such host', double-click deploy\windows\fix-docker-dns.bat in $Repo, then run this again." }
    Good "new passwords saved in deploy\home\.env (private: never share this file)"
  }
  if ([IO.File]::ReadAllText($EnvFile) -notmatch '(?m)^COMPOSE_FILE=') {
    $light = "", "# Light mode (compose.light.yaml). Remove the next two lines for full mode.",
             "COMPOSE_PATH_SEPARATOR=:", "COMPOSE_FILE=compose.yaml:compose.light.yaml", ""
    [IO.File]::AppendAllText($EnvFile, ($light -join "`n"))
  }
  if (-not (Quiet 'docker compose config -q')) { StopHere "Docker can't read the settings in $Stack . Send Claude a photo of this window." }
  Good "light mode is on"

  # -------------------------------------------------------------- 7
  Head 7 "Connecting youtubebuddy.com to this laptop"
  $cf = Join-Path $Stack "cloudflared"
  $cert = Join-Path $cf "cert.pem"; $creds = Join-Path $cf "tunnel.json"; $routed = Join-Path $cf "dns-routed.json"
  if (-not (Test-Path $creds) -or -not (Test-Path $routed)) {
    if (-not (Test-Path $cert)) {
      Info "Your browser opens Cloudflare. Sign in yourself, click youtubebuddy.com, then Authorize."
      Info "Leave this window open: it continues by itself after that."
      $ErrorActionPreference = "Continue"      # cloudflared prints its link as error text
      docker compose run --rm --no-deps -T tunnel tunnel login 2>&1 | ForEach-Object {
        $line = "$_".Trim()
        if ($line -match 'https://dash\.cloudflare\.com/\S+') {
          $link = $Matches[0]
          Info "If the browser didn't open, copy this link into it: $link"
          if (-not $Yes) { Start-Process $link }
        }
        elseif ($line -and $line -notmatch 'RemoteException') { Info $line }   # (5.1 shows empty lines of error text that way)
      }
      $ErrorActionPreference = "Stop"
      if (-not (Test-Path $cert)) { StopHere "Cloudflare was not connected. Run this again and finish the Cloudflare page (youtubebuddy.com, then Authorize)." }
      Good "signed in to Cloudflare"
    }
    if (-not (Test-Path $creds)) {
      if (Ask "Delete the OLD Cloudflare connection, so the lost ASUS can never come online as youtubebuddy.com again?") {
        docker compose run --rm --no-deps -T tunnel tunnel delete -f youtubebuddy
        if ($LASTEXITCODE) { Note "Not deleted, see the line above. If it says there is no tunnel with that name, all is fine: it was already gone." }
        else { Good "the ASUS is cut off" }
      }
      docker compose run --rm --no-deps -T tunnel tunnel create --credentials-file /root/.cloudflared/tunnel.json ("youtubebuddy-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
      if ($LASTEXITCODE -or -not (Test-Path $creds)) { StopHere "Cloudflare did not create the new connection (see the text above)." }
    }
    $id = ([IO.File]::ReadAllText($creds) | ConvertFrom-Json).TunnelID
    foreach ($name in "youtubebuddy.com", "www.youtubebuddy.com") {
      docker compose run --rm --no-deps -T tunnel tunnel route dns -f $id $name
      if ($LASTEXITCODE) { StopHere "Cloudflare did not point $name to this laptop (see the text above)." }
    }
    [IO.File]::WriteAllText($routed, "{""tunnel"": ""$id""}")
    # The sign-in file can change your whole Cloudflare setup and the server doesn't need it to run, so don't leave it on a laptop.
    Remove-Item $cert -ErrorAction SilentlyContinue
  }
  Good "youtubebuddy.com points to this laptop"

  # -------------------------------------------------------------- 8
  Head 8 "Building and starting the site (the first time takes 10-30 minutes, mostly downloads)"
  foreach ($step in "pull db storage tunnel", "build web") {
    $a = $step -split " "
    docker compose @a
    if ($LASTEXITCODE) { Note "That didn't work. Trying once more in 20 seconds..."; Start-Sleep -Seconds 20; docker compose @a }
    if ($LASTEXITCODE) { StopHere "The download or build failed. If the text above says 'no such host' or 'lookup', double-click deploy\windows\fix-docker-dns.bat in $Repo . Then run this again." }
  }
  docker compose up -d
  $started = ($LASTEXITCODE -eq 0)
  if ($started) { Info "Waiting for the site to answer" }
  if (-not $started -or -not (WaitFor ($WaitMinutes * 60) { Answers "$Local/api/v1/health" })) {
    docker compose ps
    docker compose logs --tail 40 web
    StopHere "The site did not start properly. Send Claude a photo of the text above."
  }
  Good "the site runs on this laptop"
  Quiet "docker image prune -f --filter label=com.docker.compose.project=youtubebuddy" | Out-Null   # leftovers of older versions of this app
  Info "Checking $Site from the internet"
  $online = WaitFor ([math]::Min(300, $WaitMinutes * 60)) { Answers "$Site/api/v1/health" }
  if ($online) { Good "$Site is ONLINE" }
  else {
    docker compose logs --tail 15 tunnel
    Note "$Site doesn't answer yet. First the last step, then more about that."
  }

  # -------------------------------------------------------------- 9
  Head 9 "Keeping it online"
  try {
    $exe = DockerExe
    if (-not $exe) { throw "Docker Desktop.exe is not in its usual folder" }
    $startup = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
    New-Item -ItemType Directory -Force -Path $startup | Out-Null
    $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $startup "Docker Desktop.lnk"))
    $lnk.TargetPath = $exe; $lnk.Save()
    Good "Docker and the site start by themselves when you sign in to Windows"
  }
  catch { Note "Do this yourself: Docker Desktop > Settings > General > 'Start Docker Desktop when you sign in'. Then the site comes back after a restart." }
  $answered = Join-Path $env:LOCALAPPDATA "yb-setup-answered.txt"
  $first = -not (Test-Path $answered)
  if (-not $first) { Good "sleep and nightly copy stay as you answered (to be asked again, delete $answered)" }
  else {
    $allDone = $true
    if (Ask "Keep this laptop awake while it is plugged in, even with the lid closed? (The site is offline whenever it sleeps.)") {
      powercfg /change standby-timeout-ac 0
      powercfg /change hibernate-timeout-ac 0
      powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
      powercfg /setactive SCHEME_CURRENT
      if ($LASTEXITCODE) { $allDone = $false; Note "Windows didn't allow it. Do it yourself: Settings > System > Power > Sleep > Never (plugged in)." }
      else { Good "stays awake while plugged in (on battery it sleeps as before)" }
    }
    if ($env:OneDrive) {
      Info "Last time all data was lost with the laptop. A nightly copy of the database in your own OneDrive prevents that."
      Info "It holds your users' names and emails (not videos, not passwords), so keep your Microsoft account protected."
      if (Ask "Save that copy every night?") {
        $backup = Join-Path $Stack "BACKUP-LIGHT.ps1"
        & powershell -NoProfile -ExecutionPolicy Bypass -File $backup
        if ($LASTEXITCODE) { $allDone = $false; Note "The first copy failed (see above), so no nightly copy was set up. To try again, $Again." }
        else {
          try {
            $do = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""$backup"""
            $at = New-ScheduledTaskTrigger -Daily -At "03:15"
            $how = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
            Register-ScheduledTask -TaskName "YouTube Buddy nightly copy" -Action $do -Trigger $at -Settings $how -Force | Out-Null
            Good "a copy is saved every night at 3:15 (or as soon as the laptop is on)"
          }
          catch { $allDone = $false; Note "The first copy is saved, but Windows didn't allow the nightly schedule: $($_.Exception.Message)" }
        }
      }
    }
    else { Note "No OneDrive on this laptop, so there is no copy of your data outside it. See 'Nightly copy' in deploy\home\README.md." }
    if ($allDone) { Set-Content -Path $answered -Value (Get-Date) }
  }

  if (-not $online) { StopHere "The site runs on this laptop, but $Site doesn't reach it yet. Open it in your browser in 5 minutes: if it works, all is done. If not, send Claude a photo of the text above." }
  Write-Host ""
  Write-Host "DONE. $Site runs on this laptop." -ForegroundColor Green
  if ($first) {
    Write-Host "  1. Open $Site and sign in with Google as kumarbhargav642@gmail.com."
    Write-Host "  2. Settings > Payments admin: add your UPI and PayPal again (they were in the old database)."
    Write-Host "  3. Keep the laptop plugged in and online. After a restart, sign in to Windows once."
  }
  Finish 0
}
catch {
  Write-Host ""
  Write-Host ("Unexpected problem in line {0}: {1}" -f $_.InvocationInfo.ScriptLineNumber, $_.Exception.Message) -ForegroundColor Red
  StopHere "Send Claude a photo of this window."
}
