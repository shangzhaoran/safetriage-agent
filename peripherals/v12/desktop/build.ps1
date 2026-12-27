# Rebuild the WinForms client from the offline HTML and the pinned Microsoft SDK.
# Run in Windows PowerShell with .NET Framework 4.8 installed.
[CmdletBinding()]
param([string]$Package = "", [string]$Out = (Join-Path $PSScriptRoot "dist"))
$ErrorActionPreference = "Stop"
$compiler = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$studio = Join-Path (Split-Path $PSScriptRoot -Parent) "SafeTriage.html"
if (!(Test-Path -LiteralPath $compiler) -or !(Test-Path -LiteralPath $studio)) {
    throw "The .NET Framework x64 compiler and SafeTriage.html are required."
}
if (Test-Path -LiteralPath $Out) { throw "Choose a new output directory with -Out." }
$version = "1.0.2903.40"
$expected = "ef128016dd1e51c59178c827ed5b8aa3322c57afa8675d930f8109505542ad74"
$work = Join-Path ([IO.Path]::GetTempPath()) ("SafeTriage-build-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $work | Out-Null
try {
    $zip = Join-Path $work "sdk.zip"
    if ($Package) {
        Copy-Item -LiteralPath $Package -Destination $zip
    } else {
        $url = "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$version/microsoft.web.webview2.$version.nupkg"
        Invoke-WebRequest -Uri $url -UseBasicParsing -OutFile $zip
    }
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw "WebView2 SDK digest mismatch" }
    $sdk = Join-Path $work "sdk"
    Expand-Archive -LiteralPath $zip -DestinationPath $sdk
    New-Item -ItemType Directory -Path $Out | Out-Null
    $Out = (Resolve-Path -LiteralPath $Out).Path
    $core = Join-Path $sdk "lib\net462\Microsoft.Web.WebView2.Core.dll"
    $forms = Join-Path $sdk "lib\net462\Microsoft.Web.WebView2.WinForms.dll"
    $loader = Join-Path $sdk "build\native\x64\WebView2Loader.dll"
    Copy-Item -LiteralPath $core,$forms,$loader,$studio -Destination $Out
    Copy-Item -LiteralPath (Join-Path $sdk "LICENSE.txt") -Destination (Join-Path $Out "WebView2-LICENSE.txt")
    Copy-Item -LiteralPath (Join-Path $sdk "NOTICE.txt") -Destination (Join-Path $Out "WebView2-NOTICE.txt")
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "SafeTriage.exe.config") -Destination $Out
    Get-ChildItem -LiteralPath $PSScriptRoot -Filter "*.cmd" | Copy-Item -Destination $Out
    $sources = @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter "*.cs" | ForEach-Object { $_.FullName })
    $cscArgs = @("/nologo","/target:winexe","/platform:x64","/optimize+","/codepage:65001",
        "/out:$Out\SafeTriage.exe","/resource:$studio,Studio.html","/win32icon:$PSScriptRoot\SafeTriage.ico",
        "/r:System.Windows.Forms.dll","/r:System.Drawing.dll","/r:System.Security.dll","/r:System.Web.Extensions.dll",
        "/r:$core","/r:$forms") + $sources
    & $compiler @cscArgs
    if ($LASTEXITCODE -ne 0) { throw "Compiler failed" }
    Write-Host "Created $Out\SafeTriage.exe"
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
