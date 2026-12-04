@echo off
rem LDCoord - launch the overlay without a console window
setlocal
set "SCRIPT=%~dp0ldcoord_overlay.py"

where pythonw >nul 2>nul && (
  start "" pythonw "%SCRIPT%"
  exit /b 0
)
where pyw >nul 2>nul && (
  start "" pyw "%SCRIPT%"
  exit /b 0
)
rem 没有 pythonw 时退回 python（会留一个黑框，但能用）
where python >nul 2>nul && (
  start "" python "%SCRIPT%"
  exit /b 0
)

echo [!] pythonw.exe not found. Install Python 3.8+ and enable "Add Python to PATH".
pause
exit /b 1
