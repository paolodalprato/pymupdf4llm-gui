#!/bin/bash

echo ""
echo "  Avvio PyMuPDF4LLM GUI..."
echo ""

cd "$(dirname "$0")"

python3 app.py || python app.py

if [ $? -ne 0 ]; then
    echo ""
    echo "  [ERRORE] Python non trovato o errore di avvio."
    echo "  Verifica che Python sia installato."
    echo ""
fi
