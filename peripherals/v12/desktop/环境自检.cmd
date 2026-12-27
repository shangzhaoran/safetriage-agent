@echo off
setlocal
pushd "%~dp0" || exit /b 1
echo Checking SafeTriage x64, SQLite, Windows DPAPI and WebView2...
start "" /wait "%CD%\SafeTriage.exe" --self-test
set "result=%ERRORLEVEL%"
if "%result%"=="0" (
  echo PASS. SafeTriage completed the desktop self-test.
) else (
  echo Self-test failed or was closed. Exit code %result%.
  echo Check that the entire archive, .NET Framework 4.8 and WebView2 Runtime are available.
)
echo If written, see "%LOCALAPPDATA%\SafeTriage\self-test.txt" and check its timestamp.
popd
pause
exit /b %result%
