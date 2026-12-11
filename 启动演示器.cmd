@echo off
setlocal
pushd "%~dp0" || exit /b 1

python app.py
set "app_exit=%errorlevel%"
popd
if not "%app_exit%"=="0" pause
exit /b %app_exit%
