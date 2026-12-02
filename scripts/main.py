import argparse

import cv2

import comunicacion_http
import reconocimiento_facial
import deteccion_colores
import deteccion_figuras

CAMERA_INDEX = 0
WINDOW_NAME = "Sistema de vision artificial"

# Qué detector controla los focos. Se cambia con las teclas 1, 2 y 3.
MODOS = {
    ord("1"): "rostro",
    ord("2"): "colores",
    ord("3"): "figuras",
}
MODO_INICIAL = "rostro"

# Fotogramas seguidos en que debe repetirse una lectura antes de cambiar
# los focos. Evita que los relés "tiemblen" cuando la detección parpadea.
FRAMES_ESTABLES = 5

# Colores BGR para dibujar el estado de cada foco en pantalla.
COLORES_FOCOS = {
    "azul": (255, 0, 0),
    "rojo": (0, 0, 255),
    "verde": (0, 200, 0),
    "amarillo": (0, 220, 255),
}


def calcular_leds(modo):
    """
    Traduce las variables de estado de los módulos a los 4 focos.
    Debe llamarse después de procesar() en el mismo fotograma.
    """
    leds = {"azul": False, "rojo": False, "verde": False, "amarillo": False}

    if modo == "rostro":
        # Verde: persona conocida. Rojo: persona desconocida.
        leds["verde"] = reconocimiento_facial.Conocido
        leds["rojo"] = reconocimiento_facial.Desconocido

    elif modo == "colores":
        # Se enciende el foco del mismo color detectado.
        leds["azul"] = deteccion_colores.AzulOn
        leds["rojo"] = deteccion_colores.RojoOn
        leds["verde"] = deteccion_colores.VerdeOn
        leds["amarillo"] = deteccion_colores.AmarilloOn

    elif modo == "figuras":
        # Un foco por figura (como las señales de tránsito).
        leds["amarillo"] = deteccion_figuras.trianguloOn
        leds["azul"] = deteccion_figuras.cuadradoOn
        leds["verde"] = deteccion_figuras.circuloOn
        leds["rojo"] = deteccion_figuras.HexagonoOn

    return leds


class Estabilizador:
    """Solo acepta un estado nuevo cuando se repite varios fotogramas seguidos."""

    def __init__(self, frames_necesarios):
        self.frames_necesarios = frames_necesarios
        self.estable = {"azul": False, "rojo": False, "verde": False, "amarillo": False}
        self.candidato = None
        self.repeticiones = 0

    def actualizar(self, leds):
        if leds == self.candidato:
            self.repeticiones += 1
        else:
            self.candidato = leds
            self.repeticiones = 1

        if self.repeticiones >= self.frames_necesarios:
            self.estable = leds

        return self.estable


def dibujar_estado(vista, modo, leds, usa_arduino):
    """Muestra el modo, la conexión con el Arduino y los focos encendidos."""
    if not usa_arduino:
        arduino = "Arduino: sin IP"
    elif comunicacion_http.Conectado:
        arduino = "Arduino: conectado"
    else:
        arduino = "Arduino: sin respuesta"

    textos = (
        f"Modo: {modo}  (1 rostro, 2 colores, 3 figuras, ESC salir)",
        arduino,
    )
    for i, texto in enumerate(textos):
        cv2.putText(vista, texto, (10, 25 + 25 * i), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (255, 255, 255), 2, cv2.LINE_AA)

    for i, (nombre, encendido) in enumerate(leds.items()):
        centro = (20 + 30 * i, 85)
        if encendido:
            cv2.circle(vista, centro, 11, COLORES_FOCOS[nombre], -1)
        cv2.circle(vista, centro, 11, (255, 255, 255), 2)


def leer_argumentos():
    parser = argparse.ArgumentParser(description="Sistema de visión artificial")
    parser.add_argument(
        "--arduino",
        default=comunicacion_http.ARDUINO_IP,
        help="IP del Arduino, por ejemplo 192.168.1.50 (o variable ARDUINO_IP)",
    )
    parser.add_argument("--camara", type=int, default=CAMERA_INDEX,
                        help="índice de la webcam (por defecto 0)")
    return parser.parse_args()


def main():
    argumentos = leer_argumentos()

    # Abrir la webcam una sola vez y compartir sus fotogramas.
    cap = cv2.VideoCapture(argumentos.camara)

    if not cap.isOpened():
        print("Error: no se pudo abrir la cámara.")
        return

    usa_arduino = comunicacion_http.iniciar(argumentos.arduino)
    estabilizador = Estabilizador(FRAMES_ESTABLES)
    modo = MODO_INICIAL

    print("Sistema iniciado. Teclas 1/2/3 cambian el modo. ESC para salir.")

    try:
        while True:
            ret, frame = cap.read()

            if not ret:
                print("Error: no se pudo leer un fotograma.")
                break

            # El reconocimiento facial dibuja los recuadros sobre la vista;
            # colores y figuras reciben copias limpias del fotograma.
            vista = frame.copy()
            rostro = reconocimiento_facial.procesar(vista)
            color = deteccion_colores.procesar(frame.copy())
            figura = deteccion_figuras.procesar(frame.copy())

            leds = estabilizador.actualizar(calcular_leds(modo))
            comunicacion_http.enviar_leds(**leds)

            # Mostrar los resultados en la terminal.
            print(
                f"Rostro: {rostro or 'Ninguno'} | "
                f"Color: {color or 'Ninguno'} | "
                f"Figura: {figura or 'Ninguna'} | "
                f"Modo: {modo}        ",
                end="\r",
                flush=True,
            )

            dibujar_estado(vista, modo, leds, usa_arduino)
            cv2.imshow(WINDOW_NAME, vista)

            tecla = cv2.waitKey(1) & 0xFF

            # ESC termina el programa.
            if tecla == 27:
                break

            if tecla in MODOS:
                modo = MODOS[tecla]

    except KeyboardInterrupt:
        print("\nPrograma interrumpido por el usuario.")

    finally:
        cap.release()
        cv2.destroyAllWindows()
        comunicacion_http.detener(apagar=True)
        print("\nCámara liberada. Programa finalizado.")


if __name__ == "__main__":
    main()
