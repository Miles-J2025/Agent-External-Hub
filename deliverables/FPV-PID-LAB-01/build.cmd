@echo off
setlocal
cd /d "%~dp0"
node tools/build.mjs
if errorlevel 1 exit /b 1
node tests/core.mjs
