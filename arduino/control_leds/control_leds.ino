/*
  control_leds.ino
  ----------------
  Servidor HTTP que enciende y apaga los 4 focos piloto a través del módulo
  de relés. Python (scripts/comunicacion_http.py) le envía el estado de cada
  foco según lo que detecta la webcam.

  Placa: Arduino UNO R4 WiFi (librería WiFiS3, incluida en el paquete
  "Arduino UNO R4 Boards"). También compila en un ESP32, pero ahí hay que
  cambiar los pines (en el ESP32, A0-A3 son solo de entrada).

  Rutas:
    GET /                                         Página HTML para probar desde el navegador
    GET /estado                                   {"azul":0,"rojo":0,"verde":0,"amarillo":0}
    GET /leds?azul=1&rojo=0&verde=0&amarillo=1    Cambia solo los focos indicados
    GET /apagar                                   Apaga todos

  Conexiones (Arduino -> IN del módulo de relés -> foco):
    A0  cable amarillo -> foco amarillo
    A1  cable verde    -> foco verde
    A2  cable morado   -> foco rojo
    A3  cable azul     -> foco azul
    5V (cable rojo) y GND (cable negro) alimentan el módulo de relés.

  Al arrancar, cada foco se enciende un momento en este orden:
  azul, rojo, verde, amarillo. Si el orden no coincide, corrige los pines.
*/

#if defined(ARDUINO_UNOR4_WIFI)
  #include <WiFiS3.h>
#elif defined(ESP32)
  #include <WiFi.h>
#else
  #error "Esta placa no tiene WiFi. Usa un Arduino UNO R4 WiFi o un ESP32."
#endif

// Nombre y clave de la red: copia arduino_secrets.example.h como
// arduino_secrets.h (no se sube a Git) y escribe ahí los datos reales.
#if __has_include("arduino_secrets.h")
  #include "arduino_secrets.h"
#else
  #define SECRET_SSID "NOMBRE_DE_LA_RED"
  #define SECRET_PASS "CLAVE_DE_LA_RED"
#endif

// ------------------------------ Configuración ------------------------------

const uint8_t PIN_AMARILLO = A0;  // cable amarillo
const uint8_t PIN_VERDE    = A1;  // cable verde
const uint8_t PIN_ROJO     = A2;  // cable morado
const uint8_t PIN_AZUL     = A3;  // cable azul

// Los módulos de relés con optoacoplador casi siempre se activan con LOW.
// Si los focos quedan encendidos cuando deberían estar apagados, pon false.
const bool RELE_ACTIVO_EN_BAJO = true;

// Enciende cada foco medio segundo al arrancar para comprobar el cableado.
const bool PRUEBA_AL_INICIAR = true;

const uint16_t PUERTO_HTTP = 80;
const unsigned long ESPERA_LECTURA_MS = 1000;     // máximo para leer una petición
const unsigned long REVISION_WIFI_MS = 5000;      // cada cuánto revisar la conexión
const unsigned long ESPERA_CONEXION_MS = 15000;   // por intento de conexión

// ---------------------------------------------------------------------------

struct Foco {
  const char* nombre;    // nombre usado en las rutas HTTP
  const char* colorCss;  // color en la página HTML
  uint8_t pin;
  bool encendido;
};

Foco focos[] = {
  {"azul",     "#1e6fd9", PIN_AZUL,     false},
  {"rojo",     "#d62828", PIN_ROJO,     false},
  {"verde",    "#2a9d4b", PIN_VERDE,    false},
  {"amarillo", "#e9b10a", PIN_AMARILLO, false},
};
const uint8_t TOTAL_FOCOS = sizeof(focos) / sizeof(focos[0]);

WiFiServer servidor(PUERTO_HTTP);
unsigned long ultimaRevisionWifi = 0;


// ------------------------------ Focos / relés ------------------------------

void escribirFoco(Foco& foco, bool encender) {
  foco.encendido = encender;
  bool nivelAlto = RELE_ACTIVO_EN_BAJO ? !encender : encender;
  digitalWrite(foco.pin, nivelAlto ? HIGH : LOW);
}

void apagarTodos() {
  for (uint8_t i = 0; i < TOTAL_FOCOS; i++) {
    escribirFoco(focos[i], false);
  }
}

void pruebaDeFocos() {
  Serial.println("Prueba de focos:");
  for (uint8_t i = 0; i < TOTAL_FOCOS; i++) {
    Serial.print("  ");
    Serial.println(focos[i].nombre);
    escribirFoco(focos[i], true);
    delay(600);
    escribirFoco(focos[i], false);
    delay(150);
  }
}

String estadoJson() {
  String json = "{";
  for (uint8_t i = 0; i < TOTAL_FOCOS; i++) {
    if (i > 0) json += ",";
    json += "\"";
    json += focos[i].nombre;
    json += "\":";
    json += focos[i].encendido ? "1" : "0";
  }
  json += "}";
  return json;
}

// Aplica una consulta tipo "azul=1&rojo=0". Los nombres que no existan se ignoran.
void aplicarConsulta(const String& consulta) {
  int inicio = 0;
  while (inicio < (int)consulta.length()) {
    int fin = consulta.indexOf('&', inicio);
    if (fin < 0) fin = consulta.length();

    String par = consulta.substring(inicio, fin);
    int igual = par.indexOf('=');
    if (igual > 0) {
      String nombre = par.substring(0, igual);
      String valor = par.substring(igual + 1);
      bool encender = (valor == "1" || valor == "true" || valor == "on");

      for (uint8_t i = 0; i < TOTAL_FOCOS; i++) {
        if (nombre == focos[i].nombre) {
          escribirFoco(focos[i], encender);
        }
      }
    }
    inicio = fin + 1;
  }
}


// ---------------------------------- HTTP ----------------------------------

String paginaHtml() {
  String html;
  html.reserve(1800);
  html += F("<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Control de focos</title><style>"
            "body{font-family:sans-serif;max-width:420px;margin:2em auto;padding:0 1em}"
            ".f{display:flex;align-items:center;gap:.6em;margin:.8em 0}"
            ".p{width:1.4em;height:1.4em;border-radius:50%;border:2px solid #555}"
            ".n{flex:1;text-transform:capitalize}"
            "a{padding:.4em .8em;border:1px solid #888;border-radius:6px;"
            "text-decoration:none;color:#000}"
            "</style></head><body><h1>Control de focos</h1>");

  for (uint8_t i = 0; i < TOTAL_FOCOS; i++) {
    html += "<div class='f'><span class='p' style='background:";
    html += focos[i].encendido ? focos[i].colorCss : "#ddd";
    html += "'></span><span class='n'>";
    html += focos[i].nombre;
    html += "</span><a href='/?";
    html += focos[i].nombre;
    html += focos[i].encendido ? "=0'>Apagar</a></div>" : "=1'>Encender</a></div>";
  }

  html += F("<p><a href='/?azul=0&rojo=0&verde=0&amarillo=0'>Apagar todos</a></p>"
            "</body></html>");
  return html;
}

void responder(WiFiClient& cliente, int codigo, const char* tipo, const String& cuerpo) {
  String respuesta;
  respuesta.reserve(cuerpo.length() + 200);
  respuesta += "HTTP/1.1 ";
  respuesta += codigo;
  respuesta += codigo == 200 ? " OK" : (codigo == 404 ? " Not Found" : " Bad Request");
  respuesta += "\r\nContent-Type: ";
  respuesta += tipo;
  respuesta += "\r\nContent-Length: ";
  respuesta += cuerpo.length();
  respuesta += "\r\nAccess-Control-Allow-Origin: *"
               "\r\nCache-Control: no-store"
               "\r\nConnection: close\r\n\r\n";
  respuesta += cuerpo;

  // Un solo envío: en el UNO R4 WiFi cada print() es una orden al módulo WiFi.
  cliente.print(respuesta);
  delay(2);
  cliente.stop();
}

void atenderCliente(WiFiClient& cliente) {
  cliente.setTimeout(ESPERA_LECTURA_MS);

  // Primera línea, por ejemplo: "GET /leds?azul=1&rojo=0 HTTP/1.1"
  String peticion = cliente.readStringUntil('\n');
  peticion.trim();

  // Descartar el resto de encabezados hasta la línea vacía.
  while (cliente.connected()) {
    String linea = cliente.readStringUntil('\n');
    if (linea.length() <= 1) break;
  }

  int inicioUrl = peticion.indexOf(' ');
  int finUrl = peticion.indexOf(' ', inicioUrl + 1);
  if (!peticion.startsWith("GET ") || finUrl < 0) {
    responder(cliente, 400, "application/json", "{\"error\":\"peticion invalida\"}");
    return;
  }

  String url = peticion.substring(inicioUrl + 1, finUrl);
  String ruta = url;
  String consulta = "";
  int interrogacion = url.indexOf('?');
  if (interrogacion >= 0) {
    ruta = url.substring(0, interrogacion);
    consulta = url.substring(interrogacion + 1);
  }

  String antes = estadoJson();

  if (ruta == "/" || ruta == "/leds") {
    aplicarConsulta(consulta);
  } else if (ruta == "/apagar") {
    apagarTodos();
  }

  String despues = estadoJson();
  if (despues != antes) {
    Serial.print(url);
    Serial.print(" -> ");
    Serial.println(despues);
  }

  if (ruta == "/") {
    responder(cliente, 200, "text/html; charset=utf-8", paginaHtml());
  } else if (ruta == "/estado" || ruta == "/leds" || ruta == "/apagar") {
    responder(cliente, 200, "application/json", despues);
  } else {
    responder(cliente, 404, "application/json", "{\"error\":\"ruta no encontrada\"}");
  }
}


// ---------------------------------- WiFi ----------------------------------

void conectarWifi() {
#if defined(ARDUINO_UNOR4_WIFI)
  if (WiFi.status() == WL_NO_MODULE) {
    Serial.println("No se encontró el módulo WiFi. Programa detenido.");
    while (true) {}
  }
#endif

  if (strcmp(SECRET_SSID, "NOMBRE_DE_LA_RED") == 0) {
    Serial.println("Falta configurar la red: copia arduino_secrets.example.h");
    Serial.println("como arduino_secrets.h y escribe el nombre y la clave.");
  }

  while (WiFi.status() != WL_CONNECTED) {
    Serial.print("Conectando a la red \"");
    Serial.print(SECRET_SSID);
    Serial.println("\"...");

    WiFi.begin(SECRET_SSID, SECRET_PASS);

    unsigned long inicio = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - inicio < ESPERA_CONEXION_MS) {
      delay(250);
    }
    if (WiFi.status() != WL_CONNECTED) {
      Serial.println("No se pudo conectar. Reintentando...");
    }
  }

  // El UNO R4 WiFi tarda un momento en recibir la IP por DHCP.
  unsigned long inicio = millis();
  while (WiFi.localIP()[0] == 0 && millis() - inicio < 10000) {
    delay(100);
  }

  servidor.begin();

  Serial.print("Conectado. IP del Arduino: ");
  Serial.println(WiFi.localIP());
  Serial.print("Prueba en el navegador: http://");
  Serial.println(WiFi.localIP());
}


// ------------------------------ setup / loop ------------------------------

void setup() {
  // Primero los pines, apagados, para que ningún relé se active al arrancar.
  for (uint8_t i = 0; i < TOTAL_FOCOS; i++) {
    escribirFoco(focos[i], false);
    pinMode(focos[i].pin, OUTPUT);
    escribirFoco(focos[i], false);
  }

  Serial.begin(115200);
  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {}  // Esperar el Monitor Serie (máx. 3 s)

  Serial.println();
  Serial.println("=== Control de focos por HTTP ===");

  if (PRUEBA_AL_INICIAR) {
    pruebaDeFocos();
  }

  conectarWifi();
}

void loop() {
  if (millis() - ultimaRevisionWifi >= REVISION_WIFI_MS) {
    ultimaRevisionWifi = millis();
    if (WiFi.status() != WL_CONNECTED) {
      Serial.println("Se perdió la conexión WiFi.");
      conectarWifi();
    }
  }

  WiFiClient cliente = servidor.available();
  if (cliente) {
    atenderCliente(cliente);
  }
}
