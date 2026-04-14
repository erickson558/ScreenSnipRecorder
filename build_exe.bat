@echo off
setlocal
:: ============================================================
:: build_exe.bat — Compilar ScreenSnipRecorder a ejecutable .exe
::
:: El .exe se genera en la misma carpeta que este script (--distpath .)
:: usando el ícono local .ico y sin ventana de consola (--windowed).
::
:: Uso: doble clic o ejecutar desde terminal en la carpeta del proyecto.
:: ============================================================

echo.
echo [1/3] Instalando / actualizando dependencias...
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet

echo.
echo [2/3] Compilando ejecutable con PyInstaller...
echo       - Modo: un solo archivo portable (--onefile)
echo       - Sin consola (--windowed)
echo       - Icono: simplescreenrecorder_94921.ico
echo       - Destino: carpeta actual (--distpath .)
echo.

pyinstaller ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --windowed ^
  --name ScreenSnipRecorder ^
  --icon simplescreenrecorder_94921.ico ^
  --distpath . ^
  app.py

echo.
echo [3/3] Listo.
echo       EXE generado en: %~dp0ScreenSnipRecorder.exe
echo.
pause
