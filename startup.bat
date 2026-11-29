@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1

where uv.exe >nul 2>&1 || (echo uv was not found. See docs\INSTALL_WINDOWS.md.& goto :failed)
where npm.cmd >nul 2>&1 || (echo Node.js and npm were not found. See docs\INSTALL_WINDOWS.md.& goto :failed)
where cargo.exe >nul 2>&1 || (echo Rust and Cargo were not found. See docs\INSTALL_WINDOWS.md.& goto :failed)

echo Preparing the RailWaffle Python core...
uv sync --project core --python 3.12 --locked
if errorlevel 1 goto :failed

cd /d "apps\desktop" || goto :failed
if /i "%~1"=="--prepare" goto :install
if exist "node_modules\.bin\tauri.cmd" goto :launch

:install
echo Installing the locked desktop dependencies...
call npm.cmd ci --no-audit --no-fund
if errorlevel 1 goto :failed
if /i "%~1"=="--prepare" goto :success

:launch
echo Starting RailWaffle...
call npm.cmd run tauri dev -- --no-watch
if errorlevel 1 goto :failed

:success
popd
exit /b 0

:failed
echo RailWaffle setup or startup failed. Review the message above and docs\INSTALL_WINDOWS.md.
if not defined RAILWAFFLE_NO_PAUSE pause
popd
exit /b 1
