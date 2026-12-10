# Lector Local OMR (`omr_reader`)

Motor modular en Python + OpenCV para calibración y lectura local de hojas de respuestas tamaño Carta impresas en láser y contestadas con lápiz HB / 2B, compatible directamente con `layout_manifest.json` de `test_creator`.

## Instalación

```bash
cd /Users/isaaciturralde/Documents/test_creator/omr_reader
.venv/bin/pip install -r requirements.txt
```

## Uso por CLI

```bash
.venv/bin/python reader.py \
  --image ruta/a/foto_hoja.jpg \
  --manifest ruta/a/layout_manifest.json \
  --output-dir ./output
```

Con clave externa opcional (sin modificar el `manifest`):

```bash
.venv/bin/python reader.py \
  --image ruta/a/foto_hoja.jpg \
  --manifest ruta/a/layout_manifest.json \
  --answer-key ruta/a/clave.json \
  --output-dir ./output
```

### Salidas generadas
- `<prefijo>.json`: Estado de validación (`valida`, `motivo`), metadatos, fiduciales, respuestas por pregunta (`["A"]`, `["A", "D"]` o `null`), puntajes y calificación.
- `<prefijo>.txt`: Reporte legible en texto plano con tabla de puntajes por burbuja para calibración.
- `debug_overlay.png`: Lienzo normalizado `1500 x 2000 px` con esquinas etiquetadas (`TL (HUECO)`, `TR`, `BR`, `BL`), círculos de muestreo, puntaje por burbuja y lectura asignada por fila.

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
