@echo off
title PyMuPDF4LLM GUI
echo.
echo  Avvio PyMuPDF4LLM GUI...
echo.

cd /d "%~dp0"

python app.py
if %errorlevel% neq 0 (
    echo.
    echo  [ERRORE] Python non trovato o errore di avvio.
    echo  Verifica che Python sia installato e nel PATH.
    echo.
    pause
)
