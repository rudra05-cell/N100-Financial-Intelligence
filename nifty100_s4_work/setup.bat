@echo off
echo.
echo  =====================================================
echo  Nifty 100 Financial Intelligence Platform - Setup
echo  =====================================================
echo.
echo [1/3] Installing Python dependencies...
python -m pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo ERROR: pip install failed.
    pause & exit /b 1
)
echo     Done.
echo.
echo [2/3] Building platform (ETL, KPIs, NLP, Clustering)...
python run_all.py --build
if %errorlevel% neq 0 (
    echo ERROR: Build failed. Check output above.
    pause & exit /b 1
)
echo.
echo [3/3] Running tests...
python run_all.py --test
echo.
echo  =====================================================
echo  SETUP COMPLETE
echo  =====================================================
echo.
echo  Launch dashboard:  python run_all.py --dashboard
echo  Launch API:        python run_all.py --api
echo  Run tests:         python run_all.py --test
echo  Generate PDFs:     python run_all.py --report
echo.
pause
