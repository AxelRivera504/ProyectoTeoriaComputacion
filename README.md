# ProyectoTeoriaComputacion

Sistema de visión artificial con webcam que **detecta rostros, colores y
figuras** y, según lo que ve, enciende 4 focos piloto (azul, rojo, verde y
amarillo) a través de un **Arduino UNO R4 WiFi** y un módulo de relés. La PC y
el Arduino se comunican por **HTTP** sobre WiFi.

### Infraestructura

![Infraestructura del sistema](docs/infraestructura.svg)

### Circuito

![Circuito: Arduino, módulo de relés y focos](docs/circuito.svg)

> El lado de potencia (fuente, cables rojo, verde y negro de los focos) se
> dedujo de las fotos: confirmar el voltaje de los focos antes de energizar.

## Contenido

1. [Requisitos](#1-requisitos)
2. [Instalar Python y las librerías](#2-instalar-python-y-las-librerías)
3. [Preparar el Arduino](#3-preparar-el-arduino)
4. [Crear el modelo de rostros](#4-crear-el-modelo-de-rostros)
5. [Probar la comunicación PC ↔ Arduino](#5-probar-la-comunicación-pc--arduino)
6. [Ejecutar el sistema completo](#6-ejecutar-el-sistema-completo)
7. [Calibración](#7-calibración)
8. [Solución de problemas](#8-solución-de-problemas)
9. [Referencia](#9-referencia)

---

## 1. Requisitos

**Hardware**

- PC con webcam (Windows).
- Arduino UNO R4 WiFi + cable USB-C.
- Módulo de relés de 5 V (se usan 4 canales) y los 4 focos piloto ya cableados.
- Cables del Arduino al módulo de relés (ver [Conexiones](#conexiones-del-arduino)).

**Software**

- Python 3.10 o superior.
- Arduino IDE 2.x.

**Red**

- Una red WiFi de **2.4 GHz** a la que se conecten **la PC y el Arduino al
  mismo tiempo**. El WiFi de la universidad suele bloquear la comunicación
  entre dispositivos; lo más seguro es el **hotspot de un celular**.

---

## 2. Instalar Python y las librerías

Todos los comandos se ejecutan en PowerShell, desde la carpeta del proyecto.

1. Comprobar la versión de Python:

   ```powershell
   python --version
   ```

2. (Recomendado) Crear y activar un entorno virtual:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   Si PowerShell no deja ejecutar el script de activación, habilitarlo solo
   para esa ventana con `Set-ExecutionPolicy -Scope Process Bypass` y volver a
   activar.

3. Instalar las dependencias:

   ```powershell
   pip install -r requirements.txt
   ```

   > Debe ser **`opencv-contrib-python`**, no `opencv-python`: el
   > reconocimiento facial usa `cv2.face`, que solo viene en la versión
   > contrib. Si ya estaba instalado `opencv-python`, desinstalarlo primero
   > con `pip uninstall opencv-python` y volver a ejecutar el paso 3.

4. Verificar que OpenCV tiene el módulo de rostros (debe imprimir `True`):

   ```powershell
   python -c "import cv2; print(cv2.__version__, hasattr(cv2, 'face'))"
   ```

---

## 3. Preparar el Arduino

### 3.1 Instalar la placa en el IDE

1. Abrir Arduino IDE → **Herramientas → Placa → Gestor de placas**.
2. Buscar **Arduino UNO R4 Boards** e instalarlo (incluye la librería
   `WiFiS3`).
3. Conectar el Arduino por USB-C y elegir **Herramientas → Placa → Arduino
   UNO R4 WiFi** y el **Puerto** correspondiente.

### 3.2 Configurar el WiFi

1. Copiar el archivo de ejemplo:

   ```powershell
   Copy-Item arduino\control_leds\arduino_secrets.example.h arduino\control_leds\arduino_secrets.h
   ```

2. Abrir `arduino\control_leds\arduino_secrets.h` y escribir el nombre y la
   clave de la red:

   ```cpp
   #define SECRET_SSID "NombreDeLaRed"
   #define SECRET_PASS "ClaveDeLaRed"
   ```

   `arduino_secrets.h` está en `.gitignore`: la clave no se sube a Git.

### 3.3 Subir el programa

1. En el IDE: **Archivo → Abrir** → `arduino\control_leds\control_leds.ino`.
2. Pulsar **Subir** (flecha →).
3. Abrir **Herramientas → Monitor Serie** y elegir **115200 baudios**.
   Si no aparece nada, pulsar el botón **RESET** del Arduino.

### 3.4 Comprobar el cableado

Ver el [diagrama del circuito](docs/circuito.svg). Al arrancar, el Arduino enciende cada foco medio segundo en este orden:
**azul → rojo → verde → amarillo** (el Monitor Serie muestra el nombre de
cada uno).

- Si el orden no coincide o un foco no enciende, corregir los pines al
  inicio de `control_leds.ino` (`PIN_AMARILLO`, `PIN_VERDE`, `PIN_ROJO`,
  `PIN_AZUL`) y volver a subir.
- Si los focos quedan **encendidos** cuando deberían estar apagados, cambiar
  `RELE_ACTIVO_EN_BAJO` a `false` y volver a subir.

### 3.5 Anotar la IP

Cuando se conecta, el Monitor Serie muestra algo como:

```
Conectado. IP del Arduino: 192.168.43.120
Prueba en el navegador: http://192.168.43.120
```

Abrir esa dirección en el navegador (de la PC o de un celular en la misma
red): aparece una página con botones para encender y apagar cada foco. Si
funciona, el Arduino está listo.

> La IP puede cambiar cada vez que el Arduino se conecta a la red. Si algo
> deja de responder, revisar de nuevo el Monitor Serie.

---

## 4. Crear el modelo de rostros

El reconocimiento facial necesita estos archivos en `scripts/modelos/`, que
se generan con `entrenar_rostros.py`:

| Archivo | Contenido |
|---|---|
| `haarcascade_frontalface_default.xml` | Detector de rostros (se copia de OpenCV) |
| `modelo.xml` | Modelo Eigenfaces entrenado con las fotos |
| `personas.json` | Nombre de cada persona, p. ej. `{"0": "Anthony"}` |

1. Entrar a la carpeta de scripts:

   ```powershell
   cd scripts
   ```

2. Capturar el rostro (la persona frente a la cámara, con buena luz, moviendo
   un poco la cabeza). Toma 60 fotos; **ESC** termina antes:

   ```powershell
   python entrenar_rostros.py capturar Anthony
   ```

3. Entrenar el modelo:

   ```powershell
   python entrenar_rostros.py entrenar
   ```

Para agregar otra persona: repetir el paso 2 con su nombre y volver a
entrenar (paso 3). Las fotos quedan en `scripts/dataset/<Nombre>/`, que no se
sube a Git.

> `modelo.xml` pesa varios MB (unos 35 MB con 60 fotos). Para usarlo en otra
> PC, copiar la carpeta `scripts/modelos/` completa.

---

## 5. Probar la comunicación PC ↔ Arduino

Desde la carpeta `scripts`, con la IP del paso 3.5:

```powershell
python comunicacion_http.py 192.168.43.120
```

Debe encender cada foco un segundo y luego apagarlos todos. Si responde
`timed out`, ver [Solución de problemas](#8-solución-de-problemas).

---

## 6. Ejecutar el sistema completo

Desde la carpeta `scripts`:

```powershell
python main.py --arduino 192.168.43.120
```

Opciones:

- `--camara 1`: usar otra webcam (por defecto la 0).
- Sin `--arduino`, el programa funciona igual pero **sin** controlar los
  focos (útil para probar solo la visión).
- En lugar de `--arduino` se puede definir la IP una vez por sesión:
  `$env:ARDUINO_IP = "192.168.43.120"` y luego `python main.py`.

### Uso

| Tecla (en la ventana del video) | Acción |
|---|---|
| `1` | Modo **rostro** |
| `2` | Modo **colores** |
| `3` | Modo **figuras** |
| `ESC` | Salir (apaga todos los focos) |

En pantalla se ve el modo actual, el estado del Arduino (`conectado`,
`sin respuesta` o `sin IP`) y 4 círculos con los focos encendidos. En la
terminal se imprime lo que detecta cada módulo.

### Qué foco se enciende en cada modo

| Modo | Azul | Rojo | Verde | Amarillo |
|---|---|---|---|---|
| 1 Rostro | | Desconocido | Conocido | |
| 2 Colores | azul | rojo | verde | amarillo |
| 3 Figuras | cuadrado | hexágono | círculo | triángulo |

Para cambiar esta tabla, editar `calcular_leds()` en `scripts/main.py`.

---

## 7. Calibración

| Qué | Dónde | Cómo |
|---|---|---|
| Umbral de rostros | `UMBRAL_EIGENFACES` en `reconocimiento_facial.py` | Junto al nombre se muestra la distancia, p. ej. `Anthony (3200)`. Anotar la distancia con Anthony y con otras personas y poner el umbral entre ambas. Más bajo = más estricto. |
| Sensibilidad de color | `MIN_PIXELES` en `deteccion_colores.py` | Subirlo si detecta colores del fondo. |
| Tamaño mínimo de figura | `MIN_AREA` en `deteccion_figuras.py` | Subirlo si detecta figuras en el fondo. |
| Parpadeo de los relés | `FRAMES_ESTABLES` en `main.py` | Subirlo si los relés se activan y desactivan muy seguido. |

---

## 8. Solución de problemas

| Síntoma | Causa probable / solución |
|---|---|
| `OpenCV no incluye cv2.face` | Está instalado `opencv-python`. Ver paso 2.3. |
| `No se encontró el archivo: ...modelo.xml` | Falta crear el modelo (paso 4). |
| Todos salen como "Anthony" o nadie lo es | Ajustar `UMBRAL_EIGENFACES` (sección 7). |
| `Error: no se pudo abrir la cámara` | Cerrar apps que usen la cámara (Zoom, Teams) o probar `--camara 1`. |
| El Arduino no se conecta al WiFi | La red debe ser de 2.4 GHz; revisar nombre y clave en `arduino_secrets.h`. Si sigue fallando, actualizar el firmware del módulo WiFi: **Herramientas → Firmware Updater** en el IDE. |
| Pantalla dice `Arduino: sin respuesta` | PC y Arduino en la misma red; comprobar la IP en el Monitor Serie y abrirla en el navegador. Si el navegador tampoco abre, la red bloquea la conexión: usar un hotspot. |
| Los focos funcionan al revés | Cambiar `RELE_ACTIVO_EN_BAJO` (paso 3.4). |
| El orden de los focos no coincide | Corregir los pines en `control_leds.ino` (paso 3.4). |
| El Arduino se reinicia al encender varios focos | El módulo de relés consume demasiado del pin 5V: alimentarlo con una fuente de 5 V aparte (uniendo las tierras). |

---

## 9. Referencia

### Archivos

| Archivo | Qué hace |
|---|---|
| `scripts/main.py` | Abre la webcam, llama a los 3 detectores, decide qué focos encender y los envía al Arduino |
| `scripts/reconocimiento_facial.py` | Haar Cascade + Eigenfaces → `Conocido` / `Desconocido` |
| `scripts/deteccion_colores.py` | Color dominante en HSV → `AzulOn`, `RojoOn`, `VerdeOn`, `AmarilloOn` |
| `scripts/deteccion_figuras.py` | Contornos → `trianguloOn`, `cuadradoOn`, `circuloOn`, `HexagonoOn` |
| `scripts/comunicacion_http.py` | Envía el estado de los focos al Arduino en segundo plano |
| `scripts/entrenar_rostros.py` | Captura fotos de un rostro y crea los archivos de `scripts/modelos/` |
| `arduino/control_leds/control_leds.ino` | Servidor HTTP en el Arduino que activa los relés |
| `arduino/control_leds/arduino_secrets.example.h` | Plantilla para el nombre y la clave del WiFi |

### Conexiones del Arduino

| Pin | Cable | Foco |
|---|---|---|
| A0 | amarillo | amarillo |
| A1 | verde | verde |
| A2 | morado | rojo |
| A3 | azul | azul |
| 5V / GND | rojo / negro | alimentación del módulo de relés |

### Rutas HTTP del Arduino

| Ruta | Respuesta |
|---|---|
| `GET /` | Página HTML con botones para cada foco |
| `GET /estado` | `{"azul":0,"rojo":0,"verde":0,"amarillo":0}` |
| `GET /leds?azul=1&rojo=0&verde=0&amarillo=1` | Cambia los focos indicados y responde el estado |
| `GET /apagar` | Apaga todos y responde el estado |
