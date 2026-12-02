"""
Crea los archivos que necesita reconocimiento_facial.py en scripts/modelos/:

    haarcascade_frontalface_default.xml   detector de rostros (viene con OpenCV)
    modelo.xml                            modelo Eigenfaces entrenado
    personas.json                         etiqueta -> nombre, p. ej. {"0": "Anthony"}

Uso (desde la carpeta scripts):
    python entrenar_rostros.py capturar Anthony    # toma fotos del rostro con la webcam
    python entrenar_rostros.py entrenar            # entrena con todas las personas capturadas

Las fotos quedan en scripts/dataset/<Nombre>/. Para agregar otra persona,
se captura con su nombre y se vuelve a entrenar.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

# Mismas rutas y parámetros que usa el reconocimiento, para que coincidan.
from reconocimiento_facial import (
    FACTOR_ESCALA,
    MODELOS_DIR,
    RUTA_CASCADE,
    RUTA_MODELO,
    RUTA_PERSONAS,
    TAMANO_ROSTRO,
    VECINOS_MINIMOS,
)

DATASET_DIR = Path(__file__).resolve().parent / "dataset"
FOTOS_POR_PERSONA = 60
GUARDAR_CADA_N_FRAMES = 3  # Separar las fotos para tener poses distintas.
CAMERA_INDEX = 0


def _detector():
    """Copia el Haar Cascade de OpenCV a modelos/ (si falta) y lo carga."""
    MODELOS_DIR.mkdir(parents=True, exist_ok=True)

    if not RUTA_CASCADE.is_file():
        origen = Path(cv2.data.haarcascades) / RUTA_CASCADE.name
        shutil.copyfile(origen, RUTA_CASCADE)
        print(f"Copiado {RUTA_CASCADE.name} a {MODELOS_DIR}")

    detector = cv2.CascadeClassifier(str(RUTA_CASCADE))
    if detector.empty():
        sys.exit(f"No se pudo cargar {RUTA_CASCADE}")
    return detector


def capturar(nombre, camara):
    detector = _detector()
    carpeta = DATASET_DIR / nombre
    carpeta.mkdir(parents=True, exist_ok=True)

    # Continuar la numeración si ya había fotos de esta persona.
    existentes = len(list(carpeta.glob("*.png")))
    objetivo = existentes + FOTOS_POR_PERSONA

    cap = cv2.VideoCapture(camara)
    if not cap.isOpened():
        sys.exit("Error: no se pudo abrir la cámara.")

    print(f"Capturando {FOTOS_POR_PERSONA} fotos de {nombre}. "
          "Mueve un poco la cabeza. ESC para terminar antes.")

    guardadas = existentes
    contador_frames = 0

    try:
        while guardadas < objetivo:
            ret, frame = cap.read()
            if not ret:
                print("Error: no se pudo leer un fotograma.")
                break

            gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            rostros = detector.detectMultiScale(
                gris,
                scaleFactor=FACTOR_ESCALA,
                minNeighbors=VECINOS_MINIMOS,
            )

            if len(rostros) > 0:
                # Igual que en el reconocimiento: se usa el rostro más grande.
                x, y, ancho, alto = max(rostros, key=lambda r: r[2] * r[3])
                contador_frames += 1

                if contador_frames % GUARDAR_CADA_N_FRAMES == 0:
                    rostro = cv2.resize(
                        gris[y:y + alto, x:x + ancho],
                        TAMANO_ROSTRO,
                        interpolation=cv2.INTER_CUBIC,
                    )
                    cv2.imwrite(str(carpeta / f"rostro_{guardadas:03d}.png"), rostro)
                    guardadas += 1

                cv2.rectangle(frame, (x, y), (x + ancho, y + alto), (0, 255, 0), 2)

            cv2.putText(frame, f"{nombre}: {guardadas}/{objetivo}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA)
            cv2.imshow("Captura de rostros", frame)

            if cv2.waitKey(1) & 0xFF == 27:
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"{guardadas} fotos de {nombre} en {carpeta}")
    print("Ahora ejecuta: python entrenar_rostros.py entrenar")


def entrenar():
    _detector()  # Asegura que el Haar Cascade esté en modelos/.

    if not hasattr(cv2, "face"):
        sys.exit("OpenCV no incluye cv2.face. Instala opencv-contrib-python.")

    carpetas = sorted(p for p in DATASET_DIR.glob("*") if p.is_dir()) if DATASET_DIR.is_dir() else []
    if not carpetas:
        sys.exit(f"No hay fotos en {DATASET_DIR}. Primero: python entrenar_rostros.py capturar <Nombre>")

    imagenes = []
    etiquetas = []
    personas = {}

    for etiqueta, carpeta in enumerate(carpetas):
        fotos = sorted(carpeta.glob("*.png"))
        for foto in fotos:
            imagen = cv2.imread(str(foto), cv2.IMREAD_GRAYSCALE)
            if imagen is None:
                continue
            if imagen.shape[::-1] != TAMANO_ROSTRO:
                imagen = cv2.resize(imagen, TAMANO_ROSTRO, interpolation=cv2.INTER_CUBIC)
            imagenes.append(imagen)
            etiquetas.append(etiqueta)

        personas[str(etiqueta)] = carpeta.name
        print(f"  {etiqueta}: {carpeta.name} ({len(fotos)} fotos)")

    if len(imagenes) < 2:
        sys.exit("Se necesitan al menos 2 fotos para entrenar.")

    reconocedor = cv2.face.EigenFaceRecognizer_create()
    reconocedor.train(imagenes, np.array(etiquetas, dtype=np.int32))
    reconocedor.write(str(RUTA_MODELO))

    with RUTA_PERSONAS.open("w", encoding="utf-8") as archivo:
        json.dump(personas, archivo, ensure_ascii=False, indent=2)

    print(f"Modelo guardado en {RUTA_MODELO}")
    print(f"Personas guardadas en {RUTA_PERSONAS}")


def main():
    parser = argparse.ArgumentParser(description="Captura y entrenamiento de rostros")
    sub = parser.add_subparsers(dest="accion", required=True)

    p_capturar = sub.add_parser("capturar", help="tomar fotos de una persona")
    p_capturar.add_argument("nombre", help="nombre de la persona, p. ej. Anthony")
    p_capturar.add_argument("--camara", type=int, default=CAMERA_INDEX)

    sub.add_parser("entrenar", help="crear modelo.xml y personas.json")

    argumentos = parser.parse_args()
    if argumentos.accion == "capturar":
        capturar(argumentos.nombre, argumentos.camara)
    else:
        entrenar()


if __name__ == "__main__":
    main()
