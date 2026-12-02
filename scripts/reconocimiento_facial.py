import json
from pathlib import Path

import cv2

# Configuración

BASE_DIR = Path(__file__).resolve().parent
MODELOS_DIR = BASE_DIR / "modelos"
RUTA_CASCADE = MODELOS_DIR / "haarcascade_frontalface_default.xml"
RUTA_MODELO = MODELOS_DIR / "modelo.xml"
RUTA_PERSONAS = MODELOS_DIR / "personas.json"

# Valor de referencia tomado del programa del ingeniero.
# Debe comprobarse y ajustarse con el modelo y la cámara reales.
UMBRAL_EIGENFACES = 5700

TAMANO_ROSTRO = (150, 150)
FACTOR_ESCALA = 1.3
VECINOS_MINIMOS = 5

# Estados consultables desde main.py
Conocido = False
Desconocido = False


# Recursos cargados una sola vez.
_detector = None
_reconocedor = None
_personas = None
_error_carga_mostrado = False


def _cargar_recursos():
    """Carga el detector, el modelo Eigenfaces y el mapa de nombres."""
    global _detector, _reconocedor, _personas

    if (
        _detector is not None
        and _reconocedor is not None
        and _personas is not None
    ):
        return

    # EigenFaceRecognizer forma parte de opencv-contrib-python.
    if not hasattr(cv2, "face"):
        raise RuntimeError(
            "OpenCV no incluye cv2.face. Instala opencv-contrib-python "
            "en lugar de opencv-python."
        )

    for ruta in (RUTA_CASCADE, RUTA_MODELO, RUTA_PERSONAS):
        if not ruta.is_file():
            raise FileNotFoundError(f"No se encontró el archivo: {ruta}")

    detector = cv2.CascadeClassifier(str(RUTA_CASCADE))
    if detector.empty():
        raise RuntimeError(f"No se pudo cargar Haar Cascade: {RUTA_CASCADE}")

    reconocedor = cv2.face.EigenFaceRecognizer_create()
    reconocedor.read(str(RUTA_MODELO))

    with RUTA_PERSONAS.open("r", encoding="utf-8") as archivo:
        datos_personas = json.load(archivo)

    if not isinstance(datos_personas, dict) or not datos_personas:
        raise ValueError(
            "personas.json debe contener un objeto con etiquetas y nombres."
        )

    # Las claves JSON son texto, pero Eigenfaces devuelve etiquetas enteras.
    personas = {int(etiqueta): str(nombre) for etiqueta, nombre in datos_personas.items()}

    # Publicar los recursos solo cuando todos se hayan cargado correctamente.
    _detector = detector
    _reconocedor = reconocedor
    _personas = personas


def procesar(frame):
    global Conocido, Desconocido, _error_carga_mostrado

    # Los estados siempre se reinician al comenzar un nuevo fotograma.
    Conocido = False
    Desconocido = False

    if frame is None or frame.size == 0:
        return None

    try:
        _cargar_recursos()
    except (FileNotFoundError, RuntimeError, ValueError, OSError, json.JSONDecodeError) as error:
        if not _error_carga_mostrado:
            print(f"[Reconocimiento facial] {error}")
            print(
                "[Reconocimiento facial] No se puede identificar hasta "
                "disponer del modelo y su mapa de personas."
            )
            _error_carga_mostrado = True
        return None

    gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    rostros = _detector.detectMultiScale(
        gris,
        scaleFactor=FACTOR_ESCALA,
        minNeighbors=VECINOS_MINIMOS,
    )

    if len(rostros) == 0:
        return None

    persona_principal = None
    mayor_area = 0

    for (x, y, ancho, alto) in rostros:
        # Haar Cascade proporciona la región del rostro; Eigenfaces la identifica.
        rostro = gris[y:y + alto, x:x + ancho]
        rostro = cv2.resize(
            rostro,
            TAMANO_ROSTRO,
            interpolation=cv2.INTER_CUBIC,
        )

        etiqueta, distancia = _reconocedor.predict(rostro)

        if distancia < UMBRAL_EIGENFACES and etiqueta in _personas:
            nombre = _personas[etiqueta]
            color = (0, 255, 0)  # Verde: persona conocida.
        else:
            nombre = "Desconocido"
            color = (0, 0, 255)  # Rojo: persona no reconocida.

        cv2.rectangle(frame, (x, y), (x + ancho, y + alto), color, 2)
        cv2.putText(
            frame,
            # La distancia ayuda a calibrar UMBRAL_EIGENFACES.
            f"{nombre} ({distancia:.0f})",
            (x, max(y - 10, 20)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            color,
            2,
            cv2.LINE_AA,
        )

        area = ancho * alto
        if area > mayor_area:
            mayor_area = area
            persona_principal = nombre

    # Solo el rostro más grande determina los dos estados globales.
    if persona_principal == "Desconocido":
        Desconocido = True
    elif persona_principal is not None:
        Conocido = True

    return persona_principal
