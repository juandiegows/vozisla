@echo off
rem Descarga Python 3.12 y las dependencias fijadas en uv.lock dentro de la carpeta de VozIsla.
rem Lo ejecuta el instalador; tambien sirve para reparar una instalacion (doble clic).
setlocal
title VozIsla - instalando dependencias
set "APP=%~dp0"
set "UV_PYTHON_INSTALL_DIR=%APP%python"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_PROJECT_ENVIRONMENT=%APP%.venv"
set "UV_CACHE_DIR=%APP%cache"
set "UV_LINK_MODE=copy"
rem Descargas grandes (cuBLAS/cuDNN ~1,2 GB): mas tiempo por archivo y menos en paralelo
set "UV_HTTP_TIMEOUT=300"
set "UV_CONCURRENT_DOWNLOADS=4"

echo.
echo  VozIsla: descargando Python, Whisper y las librerias de CUDA (aprox. 2,5 GB).
echo  Puede tardar varios minutos segun tu conexion. No cierres esta ventana.
echo.

set INTENTO=1
:sync
"%APP%bin\uv.exe" sync --frozen --python 3.12 --project "%APP%."
if not errorlevel 1 goto ok
if %INTENTO% geq 3 goto fallo
set /a INTENTO+=1
echo.
echo  La descarga fallo; reintentando (%INTENTO% de 3)...
timeout /t 5 /nobreak >nul
goto sync

:fallo
echo.
echo  ERROR: no se pudieron instalar las dependencias. Revisa tu conexion a internet
echo  y vuelve a ejecutar "%APP%instalar-dependencias.cmd".
pause
exit /b 1

:ok
rem La cache solo sirve durante la instalacion: liberar el espacio
"%APP%bin\uv.exe" cache clean >nul 2>&1
if exist "%APP%cache" rmdir /s /q "%APP%cache"
echo.
echo  Listo.
exit /b 0
