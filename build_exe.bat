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
if %EXIT_CODE% neq 0 (
  popd
  exit /b %EXIT_CODE%
)

if exist "dist\dianlan\_internal\api-ms-win-core-path-l1-1-0.dll" (
  copy /Y "dist\dianlan\_internal\api-ms-win-core-path-l1-1-0.dll" "dist\dianlan\" >nul
)
if exist "dist\dianlan\_internal\ucrtbase.dll" (
  copy /Y "dist\dianlan\_internal\ucrtbase.dll" "dist\dianlan\" >nul
)
if exist "dist\dianlan\_internal\VCRUNTIME140.dll" (
  copy /Y "dist\dianlan\_internal\VCRUNTIME140.dll" "dist\dianlan\" >nul
)
if exist "dist\dianlan\_internal\VCRUNTIME140_1.dll" (
  copy /Y "dist\dianlan\_internal\VCRUNTIME140_1.dll" "dist\dianlan\" >nul
)
for %%d in (python3.dll python311.dll) do (
  if exist "dist\dianlan\_internal\%%d" (
    copy /Y "dist\dianlan\_internal\%%d" "dist\dianlan\" >nul
  )
)
popd

exit /b %EXIT_CODE%
