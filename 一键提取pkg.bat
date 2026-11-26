@echo off
setlocal

REM ============================================================
REM  Extract images from scene.pkg  (double-click to run)
REM  Put this .bat next to extract_pkg.py and scene.pkg
REM  It auto-installs dependencies then extracts images
REM ============================================================

cd /d "%~dp0"

echo ============================================
echo   Checking Python environment...
echo ============================================

set "PY=python"
python --version >nul 2>&1
if errorlevel 1 (
    py --version >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python not found. Install Python first.
        echo         https://www.python.org/downloads/
        timeout /t 10
        exit /b 1
    )
    set "PY=py"
)

echo Using Python:
%PY% --version

echo.
echo ============================================
echo   Installing dependencies (lz4, pillow, texture2ddecoder)...
echo ============================================

%PY% -m pip install -q lz4 pillow texture2ddecoder -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo ============================================
echo   Extracting scene.pkg ...
echo ============================================

%PY% extract_pkg.py scene.pkg out

echo.
echo ============================================
echo   Done! Images are collected in the out folder.
echo ============================================
echo.
timeout /t 10
