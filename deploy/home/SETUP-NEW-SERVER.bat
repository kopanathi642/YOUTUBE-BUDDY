@echo off
rem Double-click this on the laptop that should run youtubebuddy.com. It gets the newest setup from your GitHub and starts it.
rem Safe to run again: it continues where it stopped. To update the site later, just run it again.
title YouTube Buddy - new server setup
set "PS1=%TEMP%\SETUP-NEW-SERVER.ps1"
echo Getting the newest setup from GitHub...
curl.exe -fsSL --retry 3 -o "%PS1%" https://raw.githubusercontent.com/kopanathi642/YOUTUBE-BUDDY/main/deploy/home/SETUP-NEW-SERVER.ps1
if errorlevel 1 (
  echo.
  echo Could not download it. Check your internet, then double-click this file again.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %*
set "CODE=%ERRORLEVEL%"
if not "%CODE%"=="0" if not "%CODE%"=="10" if not "%CODE%"=="11" pause
exit /b %CODE%
