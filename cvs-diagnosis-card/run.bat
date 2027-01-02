@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=py -3"
py -3 --version >nul 2>&1 && goto :found
set "PY=python"
python --version >nul 2>&1 && goto :found
set PY="%LocalAppData%\Programs\Python\Python311\python.exe"
if exist %PY% goto :found
echo Python을 찾지 못했습니다.
goto :error
:found
if not exist .venv (
  %PY% -m venv .venv || goto :error
)
call .venv\Scripts\activate.bat
pip install -r requirements.txt || goto :error
streamlit run app.py
if errorlevel 1 goto :error
exit /b 0
:error
echo.
echo 실행에 실패했습니다. 위 오류 메시지를 확인하세요.
pause
