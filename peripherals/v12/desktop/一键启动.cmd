@echo off
setlocal
pushd "%~dp0" || exit /b 1
for %%F in (SafeTriage.exe Microsoft.Web.WebView2.Core.dll Microsoft.Web.WebView2.WinForms.dll WebView2Loader.dll) do (
  if not exist "%%F" (
    echo Please extract the complete ZIP. Missing %%F
    pause
    popd
    exit /b 1
  )
)
start "" "%CD%\SafeTriage.exe"
popd
endlocal
