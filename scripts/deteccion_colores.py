import cv2
import numpy as np

AzulOn = False
RojoOn = False
VerdeOn = False
AmarilloOn = False

# Cantidad mínima de píxeles del color para considerarlo detectado.
# Este valor deberá ajustarse según la resolución, distancia e iluminación.
MIN_PIXELES = 1200


def _crear_mascaras(hsv):
    """Crea una máscara binaria para cada color."""

    # Rojo.
    rojo_bajo1 = np.array([0, 120, 70])
    rojo_alto1 = np.array([10, 255, 255])
    rojo_bajo2 = np.array([170, 120, 70])
    rojo_alto2 = np.array([179, 255, 255])

    mascara_roja1 = cv2.inRange(hsv, rojo_bajo1, rojo_alto1)
    mascara_roja2 = cv2.inRange(hsv, rojo_bajo2, rojo_alto2)
    mascara_roja = cv2.bitwise_or(mascara_roja1, mascara_roja2)

    # Verde.
    verde_bajo = np.array([40, 70, 70])
    verde_alto = np.array([85, 255, 255])
    mascara_verde = cv2.inRange(hsv, verde_bajo, verde_alto)

    # Amarillo.
    amarillo_bajo = np.array([20, 100, 100])
    amarillo_alto = np.array([35, 255, 255])
    mascara_amarilla = cv2.inRange(hsv, amarillo_bajo, amarillo_alto)

    # Azul.
    azul_bajo = np.array([90, 100, 70])
    azul_alto = np.array([130, 255, 255])
    mascara_azul = cv2.inRange(hsv, azul_bajo, azul_alto)

    return {
        "azul": mascara_azul,
        "rojo": mascara_roja,
        "verde": mascara_verde,
        "amarillo": mascara_amarilla,
    }


def procesar(frame):
    """
    Recibe un fotograma BGR de OpenCV, detecta el color dominante
    entre los cuatro configurados y actualiza las variables de estado.

    Devuelve el nombre del color o None si no hay detección suficiente.
    """
    global AzulOn, RojoOn, VerdeOn, AmarilloOn

    # Reiniciar todos los estados antes de evaluar el fotograma.
    AzulOn = False
    RojoOn = False
    VerdeOn = False
    AmarilloOn = False

    if frame is None or frame.size == 0:
        return None

    # Convertir la imagen de BGR a HSV.
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    mascaras = _crear_mascaras(hsv)

    # Reducir pequeños puntos de ruido en las máscaras.
    kernel = np.ones((5, 5), np.uint8)

    cantidades = {}
    for color, mascara in mascaras.items():
        mascara = cv2.morphologyEx(
            mascara,
            cv2.MORPH_OPEN,
            kernel
        )
        cantidades[color] = cv2.countNonZero(mascara)

    # Elegir el color con más píxeles detectados.
    color_detectado = max(cantidades, key=cantidades.get)

    # Si no alcanza el mínimo, no se considera una detección válida.
    if cantidades[color_detectado] < MIN_PIXELES:
        return None

    # Activar únicamente la variable del color detectado.
    if color_detectado == "azul":
        AzulOn = True
    elif color_detectado == "rojo":
        RojoOn = True
    elif color_detectado == "verde":
        VerdeOn = True
    elif color_detectado == "amarillo":
        AmarilloOn = True

    return color_detectado
