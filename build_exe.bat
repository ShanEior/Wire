@echo off
setlocal

set ROOT=%~dp0
pushd "%ROOT%frontend"
call npm run build
if errorlevel 1 (
  popd
  exit /b 1
)
popd

pushd "%ROOT%"
pyinstaller --noconfirm dianlan.spec
set EXIT_CODE=%ERRORLEVEL%
popd

exit /b %EXIT_CODE%
