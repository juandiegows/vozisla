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
rem Registro para diagnosticar fallos de instalacion
set "LOG=%APP%instalacion.log"

rem Las librerias de CUDA (~2 GB) solo sirven con GPU NVIDIA: sin ella se omiten y Whisper usa la CPU
set "EXTRAS="
where nvidia-smi >nul 2>&1 && set "EXTRAS=--extra cuda"

echo.
if defined EXTRAS (
    echo  VozIsla: GPU NVIDIA detectada. Descargando Python, Whisper y CUDA ^(aprox. 1,5 GB^).
) else (
    echo  VozIsla: sin GPU NVIDIA, se usara la CPU. Descargando Python y Whisper ^(aprox. 200 MB^).
)
echo  Puede tardar varios minutos segun tu conexion. No cierres esta ventana.
echo.

set INTENTO=1
:sync
echo [%date% %time%] intento %INTENTO% (%EXTRAS%) >> "%LOG%"
"%APP%bin\uv.exe" sync --frozen %EXTRAS% --python 3.12 --project "%APP%." 2>> "%LOG%"
echo [%date% %time%] codigo %errorlevel% >> "%LOG%"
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
echo  Detalle del error: "%LOG%"
if /i not "%~1"=="silencioso" pause
exit /b 1

:ok
rem La cache solo sirve durante la instalacion: liberar el espacio
"%APP%bin\uv.exe" cache clean >nul 2>&1
if exist "%APP%cache" rmdir /s /q "%APP%cache"
echo.
echo  Listo.
exit /b 0
