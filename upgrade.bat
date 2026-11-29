@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1

if not exist ".git" goto :archive
where git.exe >nul 2>&1 || (echo Git was not found. See docs\INSTALL_WINDOWS.md.& goto :failed)
git rev-parse --is-inside-work-tree >nul 2>&1 || goto :archive
git rev-parse --verify "@{upstream}" >nul 2>&1 || (echo This branch has no tracked upstream.& goto :failed)
git status --porcelain >nul 2>&1 || goto :failed
for /f "delims=" %%A in ('git status --porcelain') do goto :dirty

echo Updating the tracked branch. Close RailWaffle before upgrading.
git pull --ff-only
if errorlevel 1 goto :failed
call startup.bat --prepare
if errorlevel 1 goto :failed
echo Upgrade complete. Run startup.bat to open RailWaffle.
if not defined RAILWAFFLE_NO_PAUSE pause
popd
exit /b 0

:archive
echo This folder is not a Git clone. Download the new ZIP and extract it to a new folder.
goto :failed

:dirty
echo Local changes detected. Commit or save your changes before upgrading.

:failed
echo See docs\INSTALL_WINDOWS.md for upgrade instructions.
if not defined RAILWAFFLE_NO_PAUSE pause
popd
exit /b 1
