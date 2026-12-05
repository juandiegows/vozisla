# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado
[SemVer](https://semver.org/lang/es/).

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

[0.1.0]: https://github.com/juandiegows/vozisla/releases/tag/v0.1.0
