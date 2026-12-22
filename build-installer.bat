@echo off
setlocal
cd /d "%~dp0"
if not defined ISCC set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
    echo Inno Setup 6 derleyicisi bulunamadi. ISCC degiskenine ISCC.exe yolunu verin.
    exit /b 1
)
call build.bat || exit /b 1
set "LUMEN_VERSION="
for /f "delims=" %%V in ('.venv-build\Scripts\python.exe -c "from app.version import __version__; print(__version__)"') do set "LUMEN_VERSION=%%V"
"%ISCC%" "/DBundleDir=%CD%\dist\Lumen" "/DSetupOutput=%CD%\release" "/DLumenVersion=%LUMEN_VERSION%" "packaging\lumen.iss"
exit /b %ERRORLEVEL%
