@echo off
title PicoDeck stats helper
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py
echo Installing packages...
%PY% -m pip install --quiet --disable-pip-version-check pyserial psutil nvidia-ml-py pywin32 >> picodeck_stats.log 2>&1
echo Starting stats helper (keep this window open)...
%PY% picodeck_stats.py
echo.
echo Helper stopped. Log: %~dp0picodeck_stats.log
pause
