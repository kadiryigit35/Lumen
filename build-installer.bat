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
if not defined LUMEN_VERSION exit /b 1
if not defined LUMEN_SIGN_THUMBPRINT goto unsigned
rem Sertifika Windows kullanici deposunda kalir. Yalnizca parmak izini kabul et.
".venv-build\Scripts\python.exe" -c "import os,re,sys; sys.exit(0 if re.fullmatch('[0-9a-fA-F]{40}', os.environ['LUMEN_SIGN_THUMBPRINT']) else 'Gecersiz LUMEN_SIGN_THUMBPRINT')" || exit /b 1
where.exe signtool.exe >nul 2>&1 || (
    echo Windows SDK signtool.exe PATH icinde bulunamadi.
    exit /b 1
)
"%ISCC%" /DSignRelease "/SLumenSign=signtool.exe sign /sha1 %LUMEN_SIGN_THUMBPRINT% /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 $f" "/DBundleDir=%CD%\dist\Lumen" "/DSetupOutput=%CD%\release" "/DLumenVersion=%LUMEN_VERSION%" "packaging\lumen.iss" || exit /b 1
signtool.exe verify /pa "dist\Lumen\Lumen.exe" || exit /b 1
signtool.exe verify /pa "release\Lumen-Setup.exe" || exit /b 1
exit /b 0

:unsigned
echo [BILGI] Imzasiz kurulum paketi olusturuluyor. SmartScreen uyari gosterebilir.
"%ISCC%" "/DBundleDir=%CD%\dist\Lumen" "/DSetupOutput=%CD%\release" "/DLumenVersion=%LUMEN_VERSION%" "packaging\lumen.iss"
exit /b %ERRORLEVEL%
