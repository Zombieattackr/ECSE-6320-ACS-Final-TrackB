@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist "C:\msys64\ucrt64\bin\g++.exe" set "PATH=C:\msys64\ucrt64\bin;%PATH%"
where py >nul 2>&1
if errorlevel 1 (
    python reproduce.py %*
) else (
    py -3 reproduce.py %*
)
set "rc=%errorlevel%"
popd
if not defined NO_PAUSE pause
exit /b %rc%
