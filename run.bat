@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo No se encuentra .venv. Crea el entorno e instala las dependencias:
    echo   python -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    pause
    exit /b 1
)

if not exist ".env" (
    echo No existe .env. Copiando .env.example...
    copy /Y ".env.example" ".env" >nul
    echo Edita .env y añade tu OPENROUTER_API_KEY antes de continuar.
    pause
    exit /b 1
)

echo ============================================================
echo  Aurora Tech - Asistente interno
echo  Se abrira http://localhost:8501 en el navegador.
echo  Deja esta ventana abierta mientras uses la aplicacion.
echo ============================================================
echo.

.venv\Scripts\python.exe -m streamlit run streamlit_app.py

echo.
echo El servidor se ha detenido.
pause
