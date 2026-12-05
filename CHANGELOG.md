# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado
[SemVer](https://semver.org/lang/es/).

## [0.2.0] - 2026-12-05

Pensada para equipos modestos.

### Añadido
- **Modelo automático según el equipo** (opción por defecto): detecta GPU NVIDIA y su memoria, RAM y núcleos, y
  elige `large-v3-turbo`, `small`, `base` o `tiny` con la precisión adecuada (float16 / int8).
- En CPU: búsqueda voraz, hilos limitados y vista previa más espaciada para no saturar el procesador.
- Ajustes muestra el modelo en uso y el motivo; descripciones y tamaños de cada modelo.
- Variable `VOZISLA_FORCE_CPU=1` para forzar la CPU (diagnóstico).
- Capturas nuevas: modo isla, modo completo y ajustes.

### Cambiado
- El instalador solo descarga las librerías de CUDA (~2 GB) si hay GPU NVIDIA: sin ella baja ~200 MB en vez de ~1,5 GB.
- PySide6-Essentials en lugar de PySide6 completo (de 654 MB a 210 MB).
- En equipos sin NVIDIA ya no aparece el aviso de error «CUDA no disponible»: usar la CPU es lo esperado.
- Quien venga de 0.1.0 con el modelo por defecto pasa a «Automático».

### Corregido
- El instalador fallaba en Windows 10 22H2/11 al descargar dependencias (error 448, «untrusted mount point»):
  RedirectionGuard de Inno Setup se heredaba y bloqueaba el enlace que uv crea para Python. Se desactiva (el
  instalador no usa administrador, así que no protegía nada) y se guarda un registro en `instalacion.log`.
- En instalación silenciosa, un fallo de dependencias ya no deja el instalador esperando una tecla.
- La desinstalación borra también `instalacion.log`.

### Seguridad
- `filelock` 4.3.0 (dependencia indirecta) corrige 30 avisos de Dependabot; `pytest` 9.2.0 en desarrollo.

## [0.1.0] - 2026-12-04

Primera versión pública.

### Añadido
- **Isla flotante**: cápsula siempre visible arriba de la pantalla que no roba el foco. Muestra la onda del
  micrófono y el texto en vivo, se arrastra con clic sostenido (recuerda la posición) y tiene botón ✕ para cerrar.
- **Dictado en cualquier app** con atajo global (`Ctrl+Alt+Espacio`, configurable): transcribe y pega donde
  estabas escribiendo.
- **Whisper local en GPU** (faster-whisper, CUDA float16, modelo `large-v3-turbo` por defecto); si no hay CUDA
  usa CPU y lo avisa.
- Transcripción de **archivos de audio y video** (arrastrar y soltar).
- **Historial** con búsqueda y edición con guardado automático; audio de cada grabación opcional.
- Exportar a **TXT, SRT, VTT y Markdown**; quitar muletillas; ordenar puntuación; traducir al inglés.
- Bandeja del sistema, elegir micrófono y modelo, iniciar con Windows, una sola instancia.
- **Instalador para Windows** (Inno Setup, por usuario, sin administrador).

### Seguridad
- Texto pegado automáticamente en una sola línea y sin caracteres de control.
- Portapapeles excluido de la subida a la nube de Windows.
- «Escuchar audio» y arrastrar solo aceptan archivos de audio/video.
- Canal de instancia única restringido al usuario; arranque con `python -P`.

[0.2.0]: https://github.com/juandiegows/vozisla/releases/tag/v0.2.0
[0.1.0]: https://github.com/juandiegows/vozisla/releases/tag/v0.1.0
