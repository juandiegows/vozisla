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
  <img src="docs/img/modo-isla.png" width="820" alt="Modo isla: dictando dentro de un editor de notas con la isla arriba">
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

### Modo isla

Para dictar sin salir de lo que estás haciendo. La isla cambia de forma según el momento: reposo (al pasar el
ratón muestra el atajo y la ✕), grabando con la onda y el texto en vivo, transcribiendo y resultado con
**Copiar / Abrir / Cerrar**.

<p align="center">
  <img src="docs/img/isla.png" width="520" alt="Estados de la isla: reposo, grabando con texto en vivo, transcribiendo y resultado">
</p>

### Modo completo

La ventana principal (clic en **Abrir** o en el icono de la bandeja) para revisar y editar: historial con
búsqueda, editor con guardado automático, herramientas de texto y exportación. Arrastra un audio o video para
transcribirlo.

<p align="center">
  <img src="docs/img/modo-completo.png" width="820" alt="Modo completo: ventana principal grabando con la isla arriba">
</p>

## Funciona en equipos modestos

Con **Modelo: Automático** (por defecto) VozIsla mira tu equipo al arrancar y elige el modelo que va fluido:

| Tu equipo | Modelo | Cómo corre |
|---|---|---|
| GPU NVIDIA con 5 GB o más | `large-v3-turbo` | GPU, float16, búsqueda amplia |
| GPU NVIDIA de 3–4 GB | `large-v3-turbo` | GPU, int8 (la mitad de memoria) |
| GPU NVIDIA de 2 GB | `small` | GPU, int8 |
| Sin NVIDIA, 8+ hilos y 8+ GB de RAM | `small` | CPU int8 |
| Sin NVIDIA, 4+ hilos y 4+ GB de RAM | `base` | CPU int8 |
| Equipos más modestos | `tiny` | CPU int8 |

En CPU usa búsqueda voraz y una vista previa más espaciada para no saturar el procesador; la transcripción
final sigue siendo completa. Además:

- **El instalador solo descarga CUDA si hay GPU NVIDIA**: sin ella baja ~200 MB en vez de ~1,5 GB.
- La interfaz usa solo los módulos necesarios de Qt (PySide6-Essentials).
- Puedes elegir otro modelo en **Ajustes**, que además muestra qué modelo está en uso y por qué.

<p align="center">
  <img src="docs/img/ajustes.png" width="460" alt="Ajustes: modelo automático y el motor en uso">
</p>

Referencia (7 s de audio en español, CPU de escritorio actual): `tiny` 0,3 s · `base` 0,9 s · `small` 1,2 s.
En un portátil modesto espera de 3 a 5 veces más. Con GPU NVIDIA: 9,6 s de audio en ~0,3 s.

Para forzar la CPU aunque haya GPU (diagnóstico): variable de entorno `VOZISLA_FORCE_CPU=1`.

## Instalar

1. Descarga **`VozIsla-Setup-<versión>.exe`** de la [última versión](https://github.com/juandiegows/vozisla/releases/latest).
2. Ejecútalo. Se instala solo para tu usuario (no pide administrador) en `%LOCALAPPDATA%\Programs\VozIsla`.
3. Durante la instalación se descargan Python 3.12 y Whisper (**≈200 MB**), más las librerías de CUDA si
   tienes GPU NVIDIA (**≈1,5 GB** en total, 2,5 GB ya instalado). Versiones fijadas en `uv.lock`. La primera vez que dictes se
   descarga el modelo elegido para tu equipo (de 75 MB con `tiny` a 1,6 GB con `large-v3-turbo`).

> Windows SmartScreen puede advertir que el instalador no está firmado: «Más información» → «Ejecutar de todas
> formas». Puedes comprobar el archivo con el `SHA256` publicado junto a cada versión.

**Requisitos:** Windows 10/11 de 64 bits, micrófono y espacio libre: ~1 GB sin GPU NVIDIA, ~5 GB con ella.
Funciona desde 4 GB de RAM; una GPU NVIDIA lo hace casi instantáneo.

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
uv sync --extra dev --extra cuda  # .venv con las versiones de uv.lock (sin NVIDIA: quita --extra cuda)
uv run vozisla                 # o doble clic en VozIsla.cmd
uv run pytest -q               # pruebas
pwsh -File installer\build.ps1 # instalador en dist\ (requiere Inno Setup 6)
```

| Módulo (`src/vozisla`) | Responsabilidad |
|---|---|
| `island.py` | Isla flotante: estados, animación, arrastre |
| `window.py` | Ventana principal, historial, exportación y ajustes |
| `engine.py` | Whisper en un hilo propio (GPU → CPU si falla) |
| `hardware.py` | Detecta GPU/RAM/CPU y elige modelo y ajustes |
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
