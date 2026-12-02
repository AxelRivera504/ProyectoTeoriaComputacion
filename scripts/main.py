import cv2

import reconocimiento_facial
import deteccion_colores
import deteccion_figuras

CAMERA_INDEX = 0
WINDOW_NAME = "Sistema de vision artificial"


def main():
    # Abrir la webcam una sola vez y compartir sus fotogramas.
    cap = cv2.VideoCapture(CAMERA_INDEX)

    if not cap.isOpened():
        print("Error: no se pudo abrir la cámara.")
        return

    print("Sistema iniciado. Presiona ESC para salir.")

    try:
        while True:
            ret, frame = cap.read()

            if not ret:
                print("Error: no se pudo leer un fotograma.")
                break

            # Cada módulo recibe una copia del mismo fotograma.
            rostro = reconocimiento_facial.procesar(frame.copy())
            color = deteccion_colores.procesar(frame.copy())
            figura = deteccion_figuras.procesar(frame.copy())

            # Mostrar los resultados en la terminal.
            print(
                f"Rostro: {rostro or 'Ninguno'} | "
                f"Color: {color or 'Ninguno'} | "
                f"Figura: {figura or 'Ninguna'}",
                end="\r",
                flush=True,
            )

            cv2.imshow(WINDOW_NAME, frame)

            # ESC termina el programa.
            if cv2.waitKey(1) & 0xFF == 27:
                break

    except KeyboardInterrupt:
        print("\nPrograma interrumpido por el usuario.")

    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("\nCámara liberada. Programa finalizado.")


if __name__ == "__main__":
    main()
