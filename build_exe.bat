@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Installing libraries ===
python -m pip install -r requirements.txt || goto :error
echo === Building exe (takes a few minutes) ===
python -m PyInstaller --noconfirm --onefile --windowed --name WebDataCollector app.py || goto :error
echo.
echo Done: dist\WebDataCollector.exe
echo (Output files are created in the "output" folder next to the exe)
pause
exit /b 0
:error
echo Build failed. Please check the messages above.
pause
exit /b 1
