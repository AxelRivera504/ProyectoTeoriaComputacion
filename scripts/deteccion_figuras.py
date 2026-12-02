import cv2

# Estados que podrá consultar main.py.
trianguloOn = False
cuadradoOn = False
circuloOn = False
HexagonoOn = False

# Área mínima para ignorar pequeños contornos y ruido.
MIN_AREA = 1000

# Un contorno aproximado con esta cantidad de vértices o más
# se considerará un círculo.
VERTICES_MIN_CIRCULO = 8


def procesar(frame):
    """
    Recibe un fotograma BGR de OpenCV, busca contornos y clasifica
    la figura válida de mayor área.

    Devuelve el nombre de la figura o None si no encuentra una.
    """
    global trianguloOn, cuadradoOn, circuloOn, HexagonoOn

    # Reiniciar los estados en cada fotograma.
    trianguloOn = False
    cuadradoOn = False
    circuloOn = False
    HexagonoOn = False

    if frame is None or frame.size == 0:
        return None

    # Preparar la imagen para encontrar los bordes.
    gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    desenfoque = cv2.GaussianBlur(gris, (5, 5), 0)
    bordes = cv2.Canny(desenfoque, 50, 150)

    # Cerrar pequeñas interrupciones en los bordes.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    bordes = cv2.morphologyEx(bordes, cv2.MORPH_CLOSE, kernel)

    # Recuperar los contornos externos.
    contornos, _ = cv2.findContours(
        bordes,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    # Revisar primero los contornos más grandes.
    contornos = sorted(contornos, key=cv2.contourArea, reverse=True)

    for contorno in contornos:
        area = cv2.contourArea(contorno)

        if area < MIN_AREA:
            continue

        perimetro = cv2.arcLength(contorno, True)

        if perimetro == 0:
            continue

        # Aproximar el contorno a un polígono y contar sus vértices.
        epsilon = 0.02 * perimetro
        aproximacion = cv2.approxPolyDP(contorno, epsilon, True)
        vertices = len(aproximacion)

        figura = None

        if vertices == 3:
            figura = "triangulo"
            trianguloOn = True

        elif vertices == 4:
            figura = "cuadrado"
            cuadradoOn = True

        elif vertices == 6:
            figura = "hexagono"
            HexagonoOn = True

        elif vertices >= VERTICES_MIN_CIRCULO:
            figura = "circulo"
            circuloOn = True

        # Se devuelve la primera figura válida, que será la de mayor área.
        if figura is not None:
            return figura

    return None
