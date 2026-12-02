"""
Comunicación HTTP entre la PC (Python) y el Arduino.

El Arduino (arduino/control_leds/control_leds.ino) corre un servidor web
con estas rutas:

    GET /estado                                   -> {"azul":0,"rojo":0,"verde":0,"amarillo":0}
    GET /leds?azul=1&rojo=0&verde=0&amarillo=1    -> cambia los LEDs y responde el estado
    GET /apagar                                   -> apaga todos los LEDs
    GET /                                         -> página HTML para probar desde el navegador

main.py solo llama a enviar_leds(...) en cada fotograma. Las peticiones se
hacen en un hilo en segundo plano, así el video nunca se congela aunque el
Arduino tarde en responder o esté desconectado.

Prueba rápida sin cámara (enciende cada LED un segundo):
    python comunicacion_http.py 192.168.1.50
"""

import json
import os
import sys
import threading
import time
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

# Configuración

# IP del Arduino (la imprime el Monitor Serie al arrancar).
# También se puede pasar con la variable de entorno ARDUINO_IP
# o con "python main.py --arduino 192.168.1.50".
ARDUINO_IP = os.environ.get("ARDUINO_IP", "")
ARDUINO_PUERTO = 80

TIMEOUT_SEGUNDOS = 2.0

# Se reenvía el estado aunque no cambie, por si el Arduino se reinició.
REENVIO_SEGUNDOS = 2.0

LEDS = ("azul", "rojo", "verde", "amarillo")

# Estados consultables desde main.py
Conectado = False
UltimoError = None


_direccion = None
_deseado = {led: False for led in LEDS}
_candado = threading.Lock()
_hay_cambios = threading.Event()
_hilo = None
_activo = False

# Sin proxy: si Windows tiene uno configurado, urllib intentaría usarlo
# también para la IP local del Arduino.
_cliente = build_opener(ProxyHandler({}))


def _separar_direccion(direccion, puerto):
    """Acepta "192.168.1.50" o "192.168.1.50:8080"."""
    direccion = direccion.strip().removeprefix("http://").rstrip("/")
    if ":" in direccion:
        host, puerto_texto = direccion.rsplit(":", 1)
        return host, int(puerto_texto)
    return direccion, puerto


def _peticion(ruta, parametros=None):
    """Hace un GET al Arduino y devuelve el JSON de respuesta como dict."""
    host, puerto = _direccion
    url = f"http://{host}:{puerto}{ruta}"
    if parametros:
        url += "?" + urlencode(parametros)

    with _cliente.open(url, timeout=TIMEOUT_SEGUNDOS) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def _marcar_conexion(ok, error=None):
    """Actualiza el estado y avisa en la terminal solo cuando cambia."""
    global Conectado, UltimoError

    if ok and not Conectado:
        print(f"\n[Arduino] Conectado a {_direccion[0]}:{_direccion[1]}")
    elif not ok and (Conectado or UltimoError is None):
        print(f"\n[Arduino] Sin respuesta de {_direccion[0]}:{_direccion[1]} ({error})")

    Conectado = ok
    UltimoError = None if ok else str(error)


def _bucle_envio():
    enviado = None
    ultimo_envio = 0.0

    while _activo:
        _hay_cambios.wait(timeout=REENVIO_SEGUNDOS)
        _hay_cambios.clear()

        if not _activo:
            break

        with _candado:
            deseado = dict(_deseado)

        toca_reenviar = time.monotonic() - ultimo_envio >= REENVIO_SEGUNDOS
        if deseado == enviado and not toca_reenviar:
            continue

        try:
            respuesta = _peticion(
                "/leds",
                {led: int(encendido) for led, encendido in deseado.items()},
            )
            confirmado = {led: bool(respuesta.get(led)) for led in LEDS}
            if confirmado != deseado:
                raise RuntimeError(f"el Arduino respondió {respuesta}")
            enviado = deseado
            _marcar_conexion(True)
        except Exception as error:  # Red caída, timeout, respuesta rara...
            enviado = None  # Reintentar en la siguiente vuelta.
            _marcar_conexion(False, error)

        ultimo_envio = time.monotonic()


def iniciar(direccion=None, puerto=ARDUINO_PUERTO):
    """
    Arranca el hilo que envía los estados al Arduino.

    Devuelve False si no hay IP configurada: el programa sigue
    funcionando, solo que sin controlar los LEDs.
    """
    global _direccion, _hilo, _activo

    direccion = direccion or ARDUINO_IP
    if not direccion:
        print(
            "[Arduino] Sin IP configurada: los LEDs no se controlarán. "
            "Usa --arduino <IP> o la variable ARDUINO_IP."
        )
        return False

    if _hilo is not None:
        return True

    _direccion = _separar_direccion(direccion, puerto)
    _activo = True
    _hilo = threading.Thread(target=_bucle_envio, name="envio-arduino", daemon=True)
    _hilo.start()
    _hay_cambios.set()  # Enviar el estado inicial (todo apagado).
    return True


def enviar_leds(azul=False, rojo=False, verde=False, amarillo=False):
    """Guarda el estado deseado de los LEDs. No bloquea: lo envía el hilo."""
    nuevo = {
        "azul": bool(azul),
        "rojo": bool(rojo),
        "verde": bool(verde),
        "amarillo": bool(amarillo),
    }

    with _candado:
        if nuevo == _deseado:
            return
        _deseado.update(nuevo)

    _hay_cambios.set()


def detener(apagar=True):
    """Detiene el hilo y, si se pide, apaga todos los LEDs del Arduino."""
    global _hilo, _activo

    if _hilo is None:
        return

    _activo = False
    _hay_cambios.set()
    _hilo.join(timeout=TIMEOUT_SEGUNDOS + 1)
    _hilo = None

    if apagar:
        try:
            _peticion("/apagar")
        except Exception as error:
            print(f"\n[Arduino] No se pudieron apagar los LEDs: {error}")


def _prueba(direccion):
    """Enciende cada LED un segundo para comprobar la conexión y el cableado."""
    global _direccion

    _direccion = _separar_direccion(direccion, ARDUINO_PUERTO)
    print(f"Estado actual: {_peticion('/estado')}")

    for led in LEDS:
        print(f"Encendiendo {led}...")
        print(f"  Respuesta: {_peticion('/leds', {led: 1})}")
        time.sleep(1)
        _peticion("/leds", {led: 0})

    print(f"Apagando todos: {_peticion('/apagar')}")


if __name__ == "__main__":
    ip = sys.argv[1] if len(sys.argv) > 1 else ARDUINO_IP
    if not ip:
        print("Uso: python comunicacion_http.py <IP del Arduino>")
        sys.exit(1)
    _prueba(ip)
