@echo off
rem Lumen'i tek komutla .exe olarak derler:  build.bat
setlocal
cd /d "%~dp0"

if not exist "libmpv-2.dll" (
    echo [HATA] libmpv-2.dll bu klasorde yok. Derlemeden once main.py'nin yanina koyun.
    exit /b 1
)

set "BUILD_PY=.venv-build\Scripts\python.exe"
if not exist "%BUILD_PY%" (
    if exist ".venv\Scripts\python.exe" (
        ".venv\Scripts\python.exe" -m venv ".venv-build" || exit /b 1
    ) else (
        python -m venv ".venv-build" || exit /b 1
    )
)

"%BUILD_PY%" -m pip install -q -r requirements-build.txt || exit /b 1

"%BUILD_PY%" packaging\make_icon.py || exit /b 1
"%BUILD_PY%" packaging\make_version_info.py || exit /b 1

"%BUILD_PY%" -m PyInstaller --noconfirm --clean lumen.spec || exit /b 1

rem Ek araclar (yt-dlp, deno, CUDA DLL'leri) kullanici klasorlerinden alinir.
if exist "tools" xcopy /E /I /Y "tools" "dist\Lumen\tools" >nul
if exist "cuda"  xcopy /E /I /Y "cuda"  "dist\Lumen\cuda"  >nul
"%BUILD_PY%" packaging\stage_media_tools.py "dist\Lumen" || exit /b 1
start "" /wait "dist\Lumen\Lumen.exe" --check-qt
if errorlevel 1 exit /b 1

echo.
echo Hazir: dist\Lumen\Lumen.exe
echo Dagitim: dist\Lumen klasorunun tamamini zipleyin.
endlocal
