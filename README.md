# VozIsla

Dictado y transcripción de voz a texto para Windows con **modo isla**: una cápsula flotante arriba al centro
(estilo Dynamic Island) que crece mientras grabas, muestra la onda y el texto en vivo, y se recoge sola.
Whisper corre en la **GPU** (faster-whisper + CUDA float16) y todo es local: nada sale del equipo.

## Funciones

| Función | Cómo |
|---|---|
| Modo isla | Clic en la cápsula = grabar / detener. Clic sostenido y arrastrar = moverla (recuerda la posición; menú → «Centrar isla arriba»). Al pasar el ratón aparece ✕ para cerrar. Clic derecho = menú. No roba el foco. |
| Dictado en cualquier app | `Ctrl+Alt+Espacio` (configurable) graba; al repetirlo transcribe y **pega** donde estabas escribiendo |
| Vista previa en vivo | Texto provisional cada ~1,3 s mientras hablas |
| Transcribir archivos | Botón o arrastrar audio/video (mp3, wav, m4a, mp4, mkv…) a la ventana |
| Traducir | Cualquier idioma → inglés (Ajustes) |
| Historial | SQLite con búsqueda; el texto se edita y se guarda solo; audio guardado opcional |
| Herramientas de texto | Copiar, quitar muletillas (eh, mmm, «este,», «o sea,»), ordenar puntuación/mayúsculas |
| Exportar | TXT, SRT, VTT y Markdown con marcas de tiempo |
| Otros | Bandeja del sistema, elegir micrófono y modelo, iniciar con Windows, una sola instancia |

Punto de la isla en reposo: verde = Whisper en GPU, ámbar = en CPU, gris = cargando.

## Instalar y ejecutar

```powershell
cd D:\Proyectos\Personal\VozIsla
uv sync --extra dev          # crea .venv con versiones fijadas en uv.lock
.\.venv\Scripts\vozisla.exe  # o doble clic en VozIsla.cmd
```

La primera vez descarga el modelo (`large-v3-turbo`, ~1,6 GB) a la caché de Hugging Face.

## Seguridad y privacidad

- Todo local: el audio y el texto no salen del equipo (solo se descarga el modelo de Hugging Face la primera vez).
- El texto pegado automáticamente va en una sola línea y sin caracteres de control: aunque el audio venga de otra fuente, pegar en una terminal no ejecuta comandos.
- Lo copiado se marca para no subirse al portapapeles en la nube de Windows.
- «Escuchar audio» solo abre archivos de audio/video; arrastrar solo acepta esas extensiones.
- Instancia única por usuario (canal local restringido al usuario actual); arranque con `python -P` (no carga código de la carpeta actual).
- Historial y grabaciones quedan sin cifrar en `%LOCALAPPDATA%\VozIsla` (protegidos por tu cuenta de Windows): bórralos desde la app si son sensibles.

## Datos

`%LOCALAPPDATA%\VozIsla\`: `config.json`, `historial.db`, `grabaciones\*.wav`, `vozisla.log`.

## Desarrollo

```powershell
.\.venv\Scripts\python -m pytest -q
```

Módulos (`src/vozisla`): `island.py` (isla), `window.py` (ventana y ajustes), `engine.py` (Whisper en hilo),
`audio.py` (micrófono), `history.py` (SQLite), `textools.py` (limpieza/exportación), `winutil.py` (atajo global,
pegado, ventana sin foco, inicio con Windows), `app.py` (orquestación).
