# VIN-AI para VinSearch online: agente de IA que busca códigos OEM de repuestos por VIN

[![Licencia: GPL v3](https://img.shields.io/badge/Licencia-GPLv3-blue.svg)](LICENSE)

**VIN-AI** es un agente de inteligencia artificial de código abierto que busca **códigos OEM de repuestos en
VinSearch online** por ti. Le das el VIN (número de chasis) del vehículo y los nombres de las piezas, tal como
los escribe tu equipo. VIN-AI abre el catálogo electrónico de repuestos (EPC) correcto dentro de VinSearch:
ETKA para Audi y Volkswagen, BMW, Toyota, Nissan, Hyundai, Kia, Peugeot, Renault, Mercedes-Benz y más. Encuentra
cada pieza y escribe el código OEM en tu tablero de Asana.

*Read in English: [README.md](README.md)*

> **No oficial.** VIN-AI no es de VinSearch ni está afiliado ni respaldado por VinSearch. Funciona con tu propia
> suscripción a VinSearch, en tu propio navegador. Nunca inicia sesión por ti ni guarda tu contraseña.

---

## Qué hace

- **Lee el pedido.** Toma una tarea de Asana, o un archivo de texto, con el vehículo, el VIN y una pieza por
  línea, por ejemplo `FENDER DELANTERO RH` o `STOP TRASERO DERECHO`.
- **Abre el catálogo correcto.** Lo elige según el código de fabricante del VIN y abre el catálogo de esa
  marca en VinSearch. Ingresa el VIN y lo vuelve a leer para comprobarlo antes de buscar.
- **Encuentra cada pieza.** Entiende los nombres regionales de las piezas (español de Perú y Latinoamérica),
  y revisa lado izquierdo o derecho, delantero o trasero, y años de modelo.
- **No adivina.** Si más de un código sirve, marca la pieza como **DUDA** y anota las otras opciones.
- **Escribe el resultado.** Escribe `codigo …` debajo de cada pieza, como lo haría una persona, y mueve la
  tarea a *Encontrados*, *+- / Encontrados* o *No encontrados*.
- **Guarda pruebas.** Guarda una captura de pantalla y la ruta en el catálogo de cada código, para que
  cualquiera pueda revisarlo.

## Para quién es

Tiendas de repuestos, mostradores de autopartes y talleres que usan **VinSearch online** para buscar códigos
originales (OEM) y pasan horas al día haciéndolo a mano. VIN-AI hace las búsquedas mientras tu equipo atiende
otras cosas.

## La app lista para usar

El código es gratis bajo la licencia GPL-3.0. Para usarlo desde el código necesitas Python y algo de
configuración ([docs/setup.md](docs/setup.md), en inglés).

**VIN-AI.exe** es la app de Windows lista para usar, con **suscripción mensual**. No necesita Python ni la
terminal. Tienes una sola ventana con botones de Iniciar y Detener, más actualizaciones cuando VinSearch o un
catálogo cambia, y ayuda con la instalación. Para consultas: **YOUR-EMAIL-OR-WEBSITE**

## Catálogos compatibles

| Marcas | Catálogo en VinSearch |
|---|---|
| Audi, Volkswagen | ETKA |
| BMW | Catálogo de concesionario BMW |
| Toyota, Lexus, Nissan, Ford, Mazda | Catálogos de concesionario |
| Kia, Hyundai | Catálogo Snap-on |
| Peugeot, Citroën | Service Box |
| Renault | Dialogys |
| Mitsubishi | Mitsubishi Professional |
| Mercedes-Benz | Catálogo de concesionario Mercedes |
| Honda | Catálogo de concesionario Honda |
| Jeep | EPER (Dealer y Brasil) |
| Chevrolet | GMIO |
| Land Rover, Jaguar | JLR Parts Catalogue (básico) |
| Suzuki y otras | Aún sin mapear: el agente explora con cuidado |

## Tableros

- **Asana** ya funciona.
- **Un archivo de texto** también funciona, sin ningún tablero (ver [examples/](examples/)).
- **Trello, ClickUp, Monday.com y Google Sheets** están planeados. Abre un *issue* para decir cuál necesitas.

## Seguridad

- Nunca inicia sesión, nunca guarda ni escribe contraseñas. Tú inicias sesión en VinSearch.
- Rechaza las teclas F y los atajos con Ctrl, Alt y Win (F5 recargaría el escritorio remoto).
- Tiene la orden de no tocar nunca canastas, pedidos ni consultas: solo lee.
- Cuando el control de seguridad de Gemini marca una acción, responde una persona, nunca el agente.

## Velocidad, costo y precisión

- **Velocidad:** una tarea suele tardar de 1 a 3 minutos, y hasta 7 con listas largas.
- **Costo:** con `gemini-3.8-flash` y los precios de enero de 2027, una tarea costó en promedio **US$0,16**
  (de US$0,07 a 0,30), que pagas a Google con tu propia clave de Gemini.
- **Precisión:** en la primera prueba completa con 24 tareas reales de una tienda, 22 dieron el código de la
  tienda como mejor respuesta. Las otras dos se detuvieron a propósito: un VIN inválido de 16 caracteres y un
  catálogo caído.
- **Revisa siempre el código antes de pedir la pieza.** Para eso cada código viene con su captura y su ruta en
  el catálogo.

## Preguntas frecuentes

**¿Qué es VinSearch online?**
Un servicio en línea que da acceso a los catálogos de repuestos de los fabricantes (EPC) mediante un
escritorio remoto en el navegador. VIN-AI es una herramienta aparte y no oficial que trabaja dentro de tu
propia sesión de VinSearch.

**¿VIN-AI necesita mi contraseña de VinSearch?**
No. Tú inicias sesión en la ventana de Chrome del agente.

**¿Puedo usarlo sin Asana?**
Sí, con un archivo de texto: `run_demo.py --input archivo.txt --all`.

**¿Es gratis?**
El código es gratis (GPL-3.0). Pagas a Google por el uso de la API de Gemini. La app lista para usar,
VIN-AI.exe, es una suscripción con actualizaciones y soporte.

## Licencia y créditos

- **Licencia:** VIN-AI es software libre bajo la [Licencia Pública General de GNU v3.0](LICENSE). Copyright ©
  2026 YOUR NAME.
- **Créditos:** el ciclo del agente y la capa del navegador están adaptados de
  [computer-use-preview](https://github.com/google/computer-use-preview) de Google (Licencia Apache 2.0).
- **Marcas:** VinSearch, ETKA y las marcas de vehículos pertenecen a sus dueños y se nombran solo para indicar
  compatibilidad.
