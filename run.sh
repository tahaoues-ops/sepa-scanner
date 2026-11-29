#!/bin/bash
echo "============================================"
echo "  SEPA Scanner - Minervini Method (Python)"
echo "============================================"
echo ""
echo "[1] تثبيت المتطلبات..."
pip install -r requirements.txt --quiet
echo ""
echo "[2] تشغيل السيرفر..."
echo ""
echo "   افتح المتصفح على: http://localhost:5000"
echo "   اضغط Ctrl+C للإيقاف"
echo ""
python app.py
