<p align="center">
  <img src="docs/img/icono.png" width="88" alt="VozIsla">
</p>

<h1 align="center">VozIsla</h1>

<p align="center">
  Dictado y transcripción de voz a texto para Windows, con una isla flotante y Whisper en tu GPU.<br>
  100 % local: tu voz no sale del equipo.
</p>

<p align="center">
  <a href="https://github.com/juandiegows/vozisla/releases/latest"><img alt="Versión" src="https://img.shields.io/github/v/release/juandiegows/vozisla?label=versi%C3%B3n"></a>
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-blue"></a>
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB">
  <img alt="CUDA" src="https://img.shields.io/badge/GPU-NVIDIA%20CUDA-76B900">
</p>

<p align="center">
  <img src="docs/img/isla.png" width="520" alt="Estados de la isla: reposo, grabando con texto en vivo, transcribiendo y resultado">
</p>

## Qué hace

Una cápsula negra vive arriba de tu pantalla. Pulsa `Ctrl+Alt+Espacio` en cualquier programa, habla, vuelve
a pulsar y el texto aparece **pegado donde estabas escribiendo**. Mientras hablas, la isla crece y muestra la
onda del micrófono y una vista previa del texto; al terminar se recoge sola.

| Función | Cómo |
|---|---|
| Isla flotante | Clic = grabar / detener · clic sostenido y arrastrar = moverla (recuerda la posición) · ✕ al pasar el ratón = cerrar · clic derecho = menú. No roba el foco. |
| Dictado en cualquier app | Atajo global `Ctrl+Alt+Espacio` (configurable): transcribe y pega en la app activa |
| Vista previa en vivo | Texto provisional cada ~1,3 s mientras hablas |
| Transcribir archivos | Botón o arrastrar audio/video (mp3, wav, m4a, ogg, flac, mp4, mkv, mov…) |
| Traducir | De cualquier idioma al inglés |
| Historial | Búsqueda, edición con guardado automático y audio de cada grabación (opcional) |
| Herramientas de texto | Copiar, quitar muletillas (eh, mmm, «este,», «o sea,»), ordenar puntuación y mayúsculas |
| Exportar | TXT, SRT, VTT y Markdown con marcas de tiempo |
| Otros | Bandeja del sistema, elegir micrófono y modelo, iniciar con Windows, una sola instancia |

El punto de la isla en reposo indica el motor: verde = Whisper en GPU, ámbar = en CPU, gris = cargando.

<p align="center">
  <img src="docs/img/ventana.png" width="820" alt="Ventana principal con historial, editor y herramientas">
</p>

## Instalar

1. Descarga **`VozIsla-Setup-<versión>.exe`** de la [última versión](https://github.com/juandiegows/vozisla/releases/latest).
2. Ejecútalo. Se instala solo para tu usuario (no pide administrador) en `%LOCALAPPDATA%\Programs\VozIsla`.
3. Durante la instalación se descargan Python 3.12, Whisper y las librerías de CUDA (**≈2,5 GB**, versiones
   fijadas en `uv.lock`). La primera vez que dictes se descarga el modelo `large-v3-turbo` (**≈1,6 GB**).

> Windows SmartScreen puede advertir que el instalador no está firmado: «Más información» → «Ejecutar de todas
> formas». Puedes comprobar el archivo con el `SHA256` publicado junto a cada versión.

**Requisitos:** Windows 10/11 de 64 bits, ~5 GB libres y un micrófono. Una GPU NVIDIA reciente lo hace casi
instantáneo (9 s de audio en ~0,3 s en una RTX 5060 Ti); sin GPU funciona en CPU, más lento.

Para desinstalar: Configuración → Aplicaciones → VozIsla. Tus datos (`%LOCALAPPDATA%\VozIsla`) y el modelo
(caché de Hugging Face) se conservan; bórralos a mano si no los quieres.

## Seguridad y privacidad

- **Todo local:** el audio y el texto no salen del equipo. Solo hay red para descargar dependencias y el modelo.
- El texto que se pega solo va en **una línea y sin caracteres de control**: aunque el micrófono capte otra
  fuente (un video, otra persona), pegar en una terminal no ejecuta comandos.
- Lo copiado se marca para **no subirse al portapapeles en la nube** de Windows.
- «Escuchar audio» y arrastrar **solo aceptan audio/video**: nunca se abre un ejecutable.
- Instancia única con canal local restringido a tu usuario; arranque con `python -P`.
- El historial y las grabaciones quedan **sin cifrar** en `%LOCALAPPDATA%\VozIsla`, protegidos por tu cuenta
  de Windows. Bórralos desde la app si contienen algo sensible.

¿Encontraste un problema de seguridad? Abre un [issue](https://github.com/juandiegows/vozisla/issues) sin
detalles explotables y lo coordinamos.

## Desarrollo

Requiere [uv](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/juandiegows/vozisla
cd vozisla
uv sync --extra dev            # .venv con las versiones de uv.lock
uv run vozisla                 # o doble clic en VozIsla.cmd
uv run pytest -q               # pruebas
pwsh -File installer\build.ps1 # instalador en dist\ (requiere Inno Setup 6)
```

| Módulo (`src/vozisla`) | Responsabilidad |
|---|---|
| `island.py` | Isla flotante: estados, animación, arrastre |
| `window.py` | Ventana principal, historial, exportación y ajustes |
| `engine.py` | Whisper en un hilo propio (GPU → CPU si falla) |
| `audio.py` | Micrófono a 16 kHz, abierto fuera del hilo de la interfaz |
| `history.py` | Historial en SQLite |
| `textools.py` | Muletillas, limpieza, saneado para pegar, SRT/VTT/MD |
| `winutil.py` | Atajo global, pegado, ventana sin foco, portapapeles, inicio con Windows |
| `app.py` | Orquestación, bandeja e instancia única |

Datos de usuario: `%LOCALAPPDATA%\VozIsla\` (`config.json`, `historial.db`, `grabaciones\`, `vozisla.log`).

Cambios por versión en [CHANGELOG.md](CHANGELOG.md).

## Licencia

[MIT](LICENSE) © 2026 Juan Diego Mejía Maestre · Hecho con cariño en
[Código Limpio](https://codigolimpio.com.co).
