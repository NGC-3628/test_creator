# OMR Studio — Diseñador y Generador de Hojas de Respuestas

Aplicación web de escritorio diseñada para crear hojas de respuestas OMR imprimibles en tamaño **Carta (US Letter: 215.9 × 279.4 mm)** y exportar simultáneamente su archivo **`layout_manifest.json`** con coordenadas normalizadas exactas sobre un lienzo **`1500 × 2000 px`** para motores de lectura en **Python + OpenCV**.

## Características principales

- **Fuente única de verdad geométrica (`src/core/omrGeometry.ts`)**: la vista previa SVG, el PDF vectorial generado con `jsPDF` y el archivo `layout_manifest.json` consumen exactamente las mismas coordenadas físicas y normalizadas.
- **Marcadores Fiduciales de Alta Precisión (4 esquinas)**:
  - Margen de seguridad (*quiet zone*) de **10 mm** respecto a los 4 bordes físicos de la hoja Carta.
  - **TL (Superior Izquierda)**: marco cuadrado hueco de **12 × 12 mm** con hueco blanco centrado de **5 × 5 mm** para detección inequívoca de rotación (`0°`, `90°`, `180°`, `270°`).
  - **TR, BL, BR**: cuadrados negros sólidos (`#000000`) de **12 × 12 mm**.
- **Sistema de Coordenadas Relativo (ROI)**:
  - Delimitado por los 4 centros fiduciales (`183.9 × 247.4 mm`) y proyectado al lienzo normalizado fijo **`1500 × 2000 px`** (`cv2.warpPerspective`).
  - **Encabezado (ROI Y: 0% – 16%)**: datos del examen/alumno a la izquierda y espacio fijo de **28 × 28 mm** con zona tranquila a la derecha para Código QR (activable/desactivable sin mover el resto de la hoja).
  - **Cuadrícula (ROI Y: 18% – 97%)**: capacidad fija de **2 columnas × 30 filas** (Columna 1: `1–30`, Columna 2: `31–60`), burbujas de **4.5 mm** de diámetro, separación uniforme de **7.5 mm** entre centros, borde `#222222` (`1.2 pt`) y letra interna `#666666`.
- **Configuración Dinámica (N = 1..60)**:
  - Dibuja únicamente las filas `1..N` en sus ranuras fijas dentro de la rejilla `2 × 30`, dejando en blanco el resto.
  - Opciones configurables globalmente y por pregunta (`A–B` hasta `A–E`) con selección múltiple de respuestas correctas.
  - **Modo Prueba / Calibración OMR** con soporte con o sin QR.

## Ejecución local

```bash
npm install
npm run dev
```

Para ejecutar las pruebas unitarias y compilar producción:

```bash
npm test
npm run build
```

## Integración con Python + OpenCV (`cv2.warpPerspective`)

1. Detecta los 4 marcadores fiduciales en la imagen capturada y ordena sus centroides usando el marcador hueco (`TL`) como referencia `0°`.
2. Aplica `cv2.getPerspectiveTransform` y `cv2.warpPerspective(img, M, (1500, 2000))` usando como destino:
   - `TL -> (0, 0)`
   - `TR -> (1500, 0)`
   - `BL -> (0, 2000)`
   - `BR -> (1500, 2000)`
3. Lee `layout_manifest.json` e inspecciona cada burbuja centrada en `[x, y]` con radio `radio_burbuja_px` (`≈ 18.27 px`).

```python
import json
import cv2
import numpy as np

with open("layout_manifest.json", "r", encoding="utf-8") as f:
    manifest = json.load(f)

W = manifest["canvas_normalizado"]["width"]   # 1500
H = manifest["canvas_normalizado"]["height"]  # 2000
r = int(round(manifest["radio_burbuja_px"] * 0.72))  # ROI interior de la burbuja

# src_pts: centroides detectados [TL, TR, BR, BL] en la fotografía
dst_pts = np.array([[0, 0], [W, 0], [W, H], [0, H]], dtype=np.float32)
M = cv2.getPerspectiveTransform(src_pts, dst_pts)
warped = cv2.warpPerspective(gray_img, M, (W, H))

for pregunta in manifest["preguntas"]:
    for letra, (cx, cy) in pregunta["coordenadas_normalizadas"].items():
        cx_i, cy_i = int(round(cx)), int(round(cy))
        patch = warped[cy_i - r : cy_i + r, cx_i - r : cx_i + r]
        # Evaluar intensidad / relleno de la burbuja...
```
