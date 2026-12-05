@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
pushd "%~dp0" || goto :folder_error
if not exist "launch-windows.ps1" goto :extract_error
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File ".\launch-windows.ps1" %*
set "status=%errorlevel%"
popd
if not "%status%"=="0" pause
exit /b %status%

:extract_error
echo Распакуй весь ZIP в одну папку. Рядом с этим файлом нужен launch-windows.ps1.
popd
pause
exit /b 1

:folder_error
echo Не удалось открыть папку калькулятора. Распакуй ZIP в свою папку и попробуй снова.
pause
exit /b 1
