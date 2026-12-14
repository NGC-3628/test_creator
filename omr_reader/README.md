# Lector Local OMR (`omr_reader`)

Motor modular en Python + OpenCV para calibración y lectura local de hojas de respuestas tamaño Carta impresas en láser y contestadas con lápiz HB / 2B, compatible directamente con `layout_manifest.json` de `test_creator`.

## Requisitos

- **Python 3.11 o 3.12** (compatible hasta `<3.14`; evita el Python 3.9 de sistema).
- Dependencias definidas en `requirements.txt` y `pyproject.toml`:
  - `opencv-python-headless`
  - `numpy`
  - `Pillow` y `pillow-heif` (para lectura portable de fotos `.heic` / `.heif` en macOS, Linux y Windows)

## Instalación

Sitúate dentro de la carpeta `omr_reader/`:

```bash
cd omr_reader
```

### macOS / Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*(También puedes instalarlo como paquete editable con `pip install -e .`.)*

## Uso por CLI

Soporta imágenes `.jpg`, `.png` y fotografías de celular `.heic` / `.heif` (decodificadas de forma portable con `pillow-heif` + `Pillow`, respetando orientación EXIF, y con respaldo de `sips` en macOS):

```bash
.venv/bin/python reader.py \
  --image pruebas/foto_hoja.heic \
  --manifest pruebas/layout_manifest.json \
  --output-dir ./output
```

*(En Windows usa `.venv\Scripts\python.exe reader.py ...`.)*

### Opciones útiles

- `--simple`: Imprime únicamente la lista línea por línea con las respuestas circuladas (ej. `1 A`, `2 C`, `7 -`).
- `--answer-key ruta/a/clave.json`: Evalúa calificación usando una clave externa sin modificar `layout_manifest.json`.
- `--output-dir ./output`: Carpeta donde se guardan `<prefijo>.json`, `<prefijo>.txt` y `debug_overlay.png`.
- `--prefix nombre`: Prefijo personalizado para `.json` y `.txt`.
- `--no-debug`: Desactiva la generación de `debug_overlay.png`.
- `--min-fill 0.24`: Sobrescribe `abs_fill_threshold` para calibración fina con lápiz HB/2B.
- `--blur-threshold 180`: Sobrescribe `blur_edge_laplacian_threshold`.

### Salidas generadas

- `<prefijo>.json`: Estado de validación (`valida`, `motivo`), metadatos, diagnóstico de alineación de cuadrícula, fiduciales, respuestas por pregunta (`["A"]`, `["A", "D"]` o `null`), puntajes y calificación.
- `<prefijo>.txt`: Reporte legible con resumen simple (`1 A`, `2 C`) y tabla de puntajes por burbuja.
- `debug_overlay.png`: Lienzo normalizado `1500 x 2000 px` con esquinas etiquetadas (`TL (HUECO)`, `TR`, `BR`, `BL`), círculos de muestreo alineados, puntaje por burbuja y lectura por fila.

## Reutilización en backend web

La función pura `read_sheet` no escribe archivos en disco y acepta tanto rutas como matrices `numpy.ndarray` (BGR) y diccionarios JSON:

```python
from omr_engine import OMRConfig, read_sheet

result = read_sheet(
    image=bgr_frame,
    manifest=manifest_dict,
    answer_key=optional_key_dict,
    config=OMRConfig(),
    return_debug_image=False,
)
payload = result.to_dict()
```

## Pruebas automatizadas

```bash
.venv/bin/python -m unittest discover -s tests -v
```
