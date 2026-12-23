# BACKUP-LIGHT.ps1 - saves a copy of the YouTube Buddy database in a folder that also exists outside this laptop
# (your OneDrive by default). SETUP-NEW-SERVER.ps1 runs it every night if you say yes.
#
# In the copy: accounts, projects, timelines, plans, payments. NOT in it: uploaded videos (too big) and passwords (.env).
# Every copy is read back before it counts. The newest 14 are kept; older ones are removed only while the new copy is about
# as big as the biggest one, so an emptied database can never push the good copies out.
# Only reads the database. How to restore: "Nightly copy" in README.md.
# Run by hand:  powershell -ExecutionPolicy Bypass -File BACKUP-LIGHT.ps1 [-Dest "E:\YB copies"]

param([string]$Dest, [int]$Keep = 14, [string]$Db = "youtubebuddy-db-1")
$ErrorActionPreference = "Stop"
if (-not $Dest) {
  if (-not $env:OneDrive) { Write-Host "No OneDrive on this laptop: give a folder with -Dest"; exit 1 }
  $Dest = Join-Path $env:OneDrive "YouTube Buddy backups"
}
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
function Log($t) {
  $line = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $t
  Write-Host $line
  Add-Content -Path (Join-Path $Dest "backup-log.txt") -Value $line
}
$tmp = Join-Path ([IO.Path]::GetTempPath()) ("yb-" + [guid]::NewGuid().ToString("N") + ".dump")
try {
  # made and read back inside the database container's own temp folder, then copied out
  docker exec $Db sh -c "pg_dump -U creator -d creator -Fc -f /tmp/yb-copy.dump && pg_restore --list /tmp/yb-copy.dump > /dev/null"
  if ($LASTEXITCODE) { throw "the database could not be copied (is Docker running?)" }
  docker cp "${Db}:/tmp/yb-copy.dump" $tmp
  if ($LASTEXITCODE -or -not (Test-Path $tmp) -or (Get-Item $tmp).Length -lt 1000) { throw "the copy did not arrive" }
  $old = @(Get-ChildItem -Path $Dest -Filter "db-*.dump" | Sort-Object Name -Descending)
  $file = Join-Path $Dest ("db-" + (Get-Date -Format "yyyy-MM-dd_HHmmss") + ".dump")
  Move-Item -Path $tmp -Destination $file
  $size = (Get-Item $file).Length
  $biggest = ($old | Measure-Object -Property Length -Maximum).Maximum
  if ($biggest -and $size -lt $biggest / 2) { Log ("saved {0:N0} KB - much smaller than an older copy ({1:N0} KB), so no old copy was removed" -f ($size / 1KB), ($biggest / 1KB)) }
  else {
    $old | Select-Object -Skip ([math]::Max(0, $Keep - 1)) | Remove-Item
    Log ("saved {0:N0} KB" -f ($size / 1KB))
  }
  exit 0
}
catch { Log "FAILED: $($_.Exception.Message)"; exit 1 }
finally {
  $ErrorActionPreference = "SilentlyContinue"
  Remove-Item $tmp
  docker exec $Db rm -f /tmp/yb-copy.dump 2>$null | Out-Null
}
