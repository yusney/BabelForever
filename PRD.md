# PRD: BabelForever, traductor de chat para WoW Forever

Dec 15, 2026 @Yusney · v2: canal de salida por píxeles (sustituye a `/chatlog`, ver Fase 0)

## Resumen

Construir desde cero BabelForever, un traductor de chat para **WoW Forever** que funcione en **Linux (Steam con Proton) y en Windows**. Muestra en el chat del juego, en español, lo que otros jugadores escriben en inglés, y permite responder en español **desde el propio juego** para que salga en inglés.

El proyecto tiene dos piezas: un **addon** de WoW en Lua y un **programa complementario multiplataforma (Linux y Windows)** en Python. El addon lee el chat y lo pinta como un pequeño bloque de píxeles de colores en la pantalla; el programa lo captura, lo traduce y lo devuelve al juego pegándolo con el portapapeles. La traducción usa una sola API: Groq, un modelo de IA con clave gratuita, elegida por ser la más rápida.

**Usuario:** un jugador hispanohablante que no sabe inglés. Todo el texto visible (mensajes, ajustes, errores, instrucciones) debe estar en español.

**Prioridad:** conversar. Un susurro recibido debe verse traducido y poder responderse en pocos segundos sin salir del juego.

**Fuera de alcance:** macOS, traducción de misiones o de la interfaz del juego, voz, y cualquier automatización de acciones de juego.

**Referencia:** el addon TranslateForever (MIT) resuelve el mismo problema solo para Windows con píxeles en pantalla y portapapeles. Este proyecto toma esas ideas, pero no reutiliza su código ni su programa. BabelForever lo sustituye: TranslateForever no estará instalado (decidido el 2026-12-15), así que la esquina superior izquierda es nuestra.

## Contexto y restricciones técnicas

La restricción principal: **un addon de WoW no puede acceder a internet, ni leer ni escribir archivos mientras se juega**. La traducción la hace un programa externo, y hace falta un canal para sacar texto del juego y otro para meterlo.

| Restricción | Consecuencia para el diseño |
| --- | --- |
| Addons sin red ni E/S de archivos en tiempo real | Un programa externo traduce; SavedVariables solo se escribe al hacer /reload o salir y no sirve |
| `/chatlog` en WoW Forever escribe con búfer: el archivo quedó vacío durante minutos y solo se volcó al cerrar el juego (Fase 0) | No sirve para conversar. El canal de salida son píxeles en pantalla, que no tienen búfer |
| WoW Forever usa el cliente moderno: versión 1.60.1, build 71427, **interfaz 16001** (confirmado en Fase 0) | El addon se escribe contra la API moderna; los addons de Classic no cargan |
| El cliente oculta los mensajes del chat a los addons en combates de jefe y campos de batalla ("secret values") | En esos momentos no se traduce. El addon lo comprueba con `issecretvalue`, no toca esos mensajes y avisa una vez por sesión |
| El canal de píxeles necesita la ventana del juego visible y sin tapar en la esquina del bloque | El programa solo lee mientras la ventana del juego existe y es visible; el bloque se dibuja encima de toda la interfaz |
| Debe funcionar en Linux (juego bajo Proton) y en Windows (juego nativo) | Una sola base de código Python con una capa de plataforma para captura, teclas, portapapeles y ventana activa. El addon es el mismo en los dos sistemas |
| La simulación de teclas cambia según el sistema | Windows: API `SendInput`. Linux: `xdotool` en X11 (el equipo del usuario usa X11). Solo se envían `Ctrl+V` y `Enter`, nunca texto tecla a tecla |
| Teclear caracteres no ASCII (ñ, á) con teclas simuladas falla a menudo | El texto viaja por el portapapeles en UTF-8; no hace falta codificarlo en ASCII |

**Canal de salida (juego → programa):** el addon escucha los eventos `CHAT_MSG_*`, codifica cada mensaje en una trama y la dibuja como un bloque de celdas de 8 colores (3 bits por celda) en la esquina superior izquierda de la pantalla. El programa captura esa región, decodifica la trama y comprueba su suma de control.

**Canal de entrada (programa → juego):** el programa pone la respuesta en el portapapeles y envía `Ctrl+V` y `Enter` a un **cuadro de texto invisible del addon** (el receptor), no a la caja del chat. El addon procesa lo pegado: lo muestra en el chat local o, si es una respuesta del jugador, lo envía con `SendChatMessage`.

## Arquitectura

```mermaid
flowchart LR
    A["Chat del juego<br/>eventos CHAT_MSG_*"] --> B["Addon BabelForever<br/>codifica en píxeles"]
    B --> C["Bloque de colores<br/>esquina superior izquierda"]
    C --> D["Programa externo<br/>captura, decodifica, traduce<br/>Linux o Windows"]
    D <--> E["Traductor web<br/>Google · MyMemory"]
    D -->|portapapeles + Ctrl+V, Enter| F["Receptor del addon<br/>cuadro de texto invisible"]
    F --> G["Chat local<br/>[ES] Kara: Hola"]
    F --> H["SendChatMessage<br/>/r en inglés"]
    I["Jugador escribe<br/>/en vale, voy"] --> B
```

El mensaje sale del juego como píxeles y vuelve como texto pegado. Lo que el jugador quiere responder sigue el mismo camino: `/en` lo pinta en píxeles, el programa lo traduce y el addon lo envía. El addon es idéntico en Linux y Windows; solo cambia la capa de plataforma del programa.

## Requisitos funcionales

### Protocolo de píxeles (compartido por addon y programa)

1. **Trama:** `cabecera | carga | CRC-16`. La cabecera lleva una marca fija `BF`, versión del protocolo, tipo (`MSG` mensaje recibido, `REPLY` respuesta del jugador), número de secuencia, canal, remitente o destinatario y longitud. La carga es el texto en UTF-8. Toda la trama se valida con CRC-16; una trama que no cuadra se descarta.
2. **Celdas:** cada celda es un cuadrado de un solo color puro (cada canal R, G, B a 0 o 255), lo que da 8 colores y 3 bits por celda. El programa decide cada canal con un umbral en 128, para tolerar gamma, filtros y escalado.
3. **Bloque:** una fila de calibración con un patrón fijo al principio permite al programa localizar el bloque, medir el tamaño real de la celda y comprobar que lee bien los colores. El tamaño de celda y el ancho del bloque se fijan en la Fase 0 (punto de partida: 256 × 64 píxeles físicos, como TranslateForever).
4. **Cola:** el addon muestra una trama cada vez, durante un tiempo mínimo configurable (punto de partida: 150 ms), y la oculta cuando la cola se vacía. El programa ignora secuencias que ya procesó.
5. **Escala:** el bloque se dibuja en píxeles físicos (`GetPhysicalScreenSize` y escala efectiva de `UIParent`), por encima de toda la interfaz y sin suavizado.

### Addon (Lua, interfaz 16001)

1. Archivo `.toc` con `## Interface: 16001` y la carpeta `BabelForever`.
2. **Lectura del chat:** registrar `CHAT_MSG_WHISPER`, `PARTY`, `PARTY_LEADER`, `RAID`, `RAID_LEADER`, `GUILD`, `OFFICER`, `SAY`, `YELL` y `CHANNEL`, según los canales activos en los ajustes. Ignorar mensajes propios y vacíos. Si el texto o el remitente es un *secret value*, no tocarlo y avisar una vez por sesión.
3. **Codificador:** convertir cada mensaje en una trama y ponerla en la cola de píxeles.
4. **Receptor:** un cuadro de texto invisible propio. El cuadro de texto convierte cada `|` pegado en `||` (comprobado en la Fase 0); el addon deshace ese escape antes de interpretar la carga. Solo toma el foco cuando el jugador no está escribiendo en otro cuadro, y lo suelta tras un tiempo límite si no llega nada. Al pulsar `Enter` decodifica lo pegado (`BF1|<tipo>|<id>|...`), une fragmentos y actúa según el tipo.
5. **Formato visible:** `[ES] [Susurro] Kara: ¿Vienes a la mazmorra?`, con un color configurable por canal, la opción de usar una pestaña de chat propia y de mostrar u ocultar el original.
6. **Responder desde el juego:** `/en <texto>` responde al último susurro; `/en <canal> <texto>` (por ejemplo `g`, `p`) responde en otro canal. El addon pinta el texto como trama `REPLY`; cuando vuelve traducido, lo envía con `SendChatMessage` desde el `Enter` del receptor, dividido en fragmentos de 255 caracteres como máximo.
7. **Ajustes** con `/babel`: activar o desactivar, canales, colores, pestaña de destino, mostrar el original, confirmar antes de enviar respuestas. Se guardan en SavedVariables.
8. Ignorar tramas o pegados malformados sin errores en pantalla; con el modo de depuración activado, mostrar un aviso breve.

### Programa complementario (Linux y Windows, Python 3)

1. **Configuración** en `~/.config/babelforever/config.toml` (Linux) o `%APPDATA%\babelforever\config.toml` (Windows): idioma propio (`es`), idioma de los demás (`en`), motor de traducción, envío automático o con confirmación, frecuencia de captura y retardos.
2. **Localizar la ventana del juego** por su título y proceso (`Wow.exe`), también bajo Proton. Solo capturar y enviar teclas si existe y está visible.
3. **Captura:** leer solo la región del bloque, varias veces por segundo (punto de partida: 20 lecturas por segundo), localizarlo con la fila de calibración, decodificar y validar el CRC.
4. **Filtros:** no traducir mensajes que ya estén en español, solo números o emojis. Conservar sin traducir los enlaces de objetos, nombres entre corchetes y códigos de color (`|c...|r`, `|H...|h`).
5. **Traducción:** un solo motor, Groq (`https://api.groq.com/openai/v1/chat/completions`, compatible con OpenAI), con la clave gratuita del usuario y el modelo más rápido disponible. Sin motores de respaldo: si Groq falla, el mensaje se muestra sin traducir con el motivo. La clave se lee de la variable `BABELFOREVER_API_KEY` o del archivo de configuración (permisos 600), nunca se guarda en el repositorio ni se muestra. Detección automática del idioma de origen, tiempo límite de 5 s, caché de frases repetidas y límite de peticiones por minuto. Diccionario pequeño de jerga de WoW (LFG, LFM, WTS, WTB, tank, heals, dps, ty, np, brb, afk) que se aplica antes de traducir.
6. **Devolución:** cola de resultados. Para cada uno: guardar el portapapeles del usuario, poner la carga `BF1|...`, enviar `Ctrl+V` y `Enter` al juego y restaurar el portapapeles. Solo si la ventana activa es la del juego y el receptor tiene el foco (el addon lo indica en el bloque de píxeles); si no, esperar.
7. **Panel de estado:** una ventana pequeña (Tkinter) con los últimos mensajes originales y traducidos, el motor activo y los errores, en español. También permite escribir una respuesta si el jugador prefiere no hacerlo desde el juego.
8. **Comprobación inicial** (`babelforever --diagnostico`): encuentra la ventana del juego, lee la fila de calibración, prueba los dos motores, el portapapeles y el envío de teclas, e informa en español de cada fallo con su solución.
9. **Capa de plataforma:** una interfaz común con una implementación por sistema. El resto del código no sabe en qué sistema corre.

| Función | Windows | Linux X11 | Linux Wayland |
| --- | --- | --- | --- |
| Captura de región | `BitBlt` / `mss` | `XGetImage` / `mss` | Sin confirmar: el juego bajo Proton suele ir por XWayland; si no se puede capturar, no se admite |
| Simular `Ctrl+V` y `Enter` | `SendInput` (vía `ctypes`) | `xdotool` | `ydotool` (demonio + permisos de `uinput`) |
| Ventana activa | `GetForegroundWindow` + título | `xdotool getactivewindow` | Limitado; depende del compositor |
| Portapapeles | API de Windows | `xclip` | `wl-copy` |
| Arranque automático | Acceso directo en la carpeta Inicio | Servicio de usuario de systemd | Servicio de usuario de systemd |

## Requisitos no funcionales y riesgos

- **Latencia:** menos de 3 s desde que llega el mensaje hasta que se ve traducido, y lo mismo desde `/en` hasta que sale la respuesta.
- **Dependencias:** Python 3.11+ con la biblioteca estándar (`tomllib`, `urllib`), Pillow para la captura y Tkinter para la ventana. Dependencias por sistema solo dentro de la capa de plataforma. Requiere una cuenta gratuita de Groq con clave de API; sin ella no se traduce.
- **Privacidad:** el texto solo sale hacia los motores de traducción. No se guarda historial en disco salvo la caché, que se puede borrar. El portapapeles del usuario se restaura tras cada pegado.
- **Instalación en Linux:** `instalar.sh` copia el addon a `Interface/AddOns`, instala el programa y opcionalmente crea el servicio de systemd.
- **Instalación en Windows:** un ejecutable empaquetado con PyInstaller y un `instalar.ps1` o instalador que copia el addon y crea el acceso directo de inicio.
- **Documentación:** README en español con una sección por sistema, con pasos para quien no programa.
- **Pruebas:** el mismo conjunto de vectores para el protocolo en Python y en Lua (trama, CRC, celdas, fragmentos), decodificación de capturas reales guardadas como imágenes de prueba, y tests del filtro y la traducción con un motor simulado. CI en GitHub Actions sobre Linux y Windows.

| Riesgo | Impacto | Mitigación |
| --- | --- | --- |
| Los colores capturados no son puros (gamma, HDR, filtros, escalado, Proton/DXVK) | Tramas ilegibles | Colores puros, umbral en 128, fila de calibración y CRC. Se verifica en la Fase 0 |
| Algo tapa la esquina del bloque (otra ventana, superposición de Steam o Discord) | No se lee nada | El diagnóstico lo detecta; posición del bloque configurable |
| El receptor roba el teclado al jugador mientras tiene el foco | Teclas de movimiento escritas en el receptor | Foco solo si nadie está escribiendo, durante el mínimo tiempo y con límite; el pegado no se hace si el jugador está tecleando |
| `SendChatMessage` está restringido en algún canal sin pulsación real | La respuesta no sale | Se envía desde el `Enter` del receptor; se verifica por canal en la Fase 0. Plan B: dejar el texto en la caja del chat para que el jugador pulse `Enter` |
| El juego oculta el chat a los addons en combates de jefe y campos de batalla | No se traduce ahí | Aviso único por sesión; los susurros fuera de combate no se ven afectados |
| El portapapeles entre Linux y el juego bajo Proton pierde los acentos | Texto roto | Se verifica en la Fase 0 con ñ, tildes y emojis |
| Wayland bloquea la captura o las teclas | Sin traducción en Linux Wayland | El equipo del usuario usa X11; Wayland se documenta como no admitido hasta verificarlo |
| Windows Defender o SmartScreen marcan el ejecutable porque captura la pantalla y simula teclas | El usuario no puede instalarlo | Publicar el código fuente, compilar en CI, explicar en el README cómo permitirlo; opción de ejecutar desde Python |
| Blizzard puede considerar las teclas simuladas como automatización | Riesgo para la cuenta | Solo se pega texto en el receptor del addon, nunca acciones de juego. Avisarlo claramente en el README |
| Groq cambia sus límites gratuitos o retira el modelo | Traducciones fallan o se limitan | Modelo configurable; caché de frases repetidas; límite de peticiones por minuto en el programa; el error se muestra en la ventana. Google gratuito y MyMemory se descartaron en la Fase 2 (Google bloqueaba la IP con 429; MyMemory traducía mal) |

## Plan por fases

Cada fase termina con una prueba que el usuario hace en el juego. No se empieza la siguiente sin superarla.

1. **Fase 0 · Verificación (sin código de producto).**
   - *Hecho en Linux (2026-12-15):* interfaz 16001 y build 71427 confirmados; `/chatlog` escribe con búfer y solo volcó al cerrar el juego, y lo que imprime un addon no llega al log (detalles en `fase0/INFORME.md`). Conclusión: se descarta `/chatlog` y se pasa a píxeles.
   - *Hecho en Linux:* captura de píxeles bajo Proton: colores exactos, 22 capturas/s, 99,9 % de tramas válidas, ninguna secuencia perdida en 60 s.
   - *Hecho en Linux:* pegado con `xclip` + `xdotool` (`Ctrl+V`, `Enter`) en un cuadro de texto del addon: UTF-8 idéntico. El cuadro convierte `|` en `||`.
   - *Hecho en Linux:* `SendChatMessage` a susurro desde el `Enter` de ese cuadro.
   - *Pendiente:* las mismas pruebas en Windows (`captura.py`, `SendInput`); grupo y hermandad, si se quieren.
   - *Aceptación:* `fase0/INFORME.md` completo por sistema. Si la captura o el pegado no funcionan, se para y se rediseña.
2. **Fase 1 · Protocolo y addon mínimo.** Codificador de tramas en Lua y decodificador en Python con los mismos vectores de prueba. El addon pinta los susurros recibidos y el receptor muestra en el chat lo que se le pega. *Aceptación:* un susurro real aparece decodificado en la terminal del programa, y pegar a mano `BF1|MSG|1|Susurro|Kara|Hola qué tal` en el receptor muestra `[ES] [Susurro] Kara: Hola qué tal`, en los dos sistemas.
3. **Fase 2 · Traducción.** El programa captura, filtra y traduce, y muestra el resultado en su ventana. *Aceptación:* un susurro real en inglés aparece traducido en la ventana en menos de 3 s, en Linux y en Windows (Windows pendiente: de momento solo hay equipo Linux).
4. **Fase 3 · Devolución al juego.** Capa de plataforma, cola, portapapeles con restauración, foco del receptor. *Aceptación:* el susurro traducido aparece en el chat del juego sin interrumpir al jugador cuando escribe, en Windows y en Linux X11. *Estado:* hecha en Linux X11 (el programa solo pega, nunca pulsa Enter); Windows pendiente.
5. **Fase 4 · Responder.** `/en`, trama `REPLY`, envío con `SendChatMessage` y confirmación opcional. *Aceptación:* el usuario escribe `/en vale, voy` y el otro jugador recibe el mensaje en inglés en menos de 3 s. *Estado:* hecha en Linux X11 (`SendChatMessage` funciona al llegar el pegado, sin Enter); además traduce grupo y banda, barra de canales, filtro de español y frases rápidas. Windows pendiente.
6. **Fase 5 · Instalación y documentación.** `instalar.sh`, ejecutable e instalador de Windows, `--diagnostico`, README en español y CI en los dos sistemas. *Aceptación:* instalación desde cero en menos de 10 minutos en cada sistema siguiendo solo el README. *Estado:* hecha en Linux X11 (`instalar.sh` en menos de un minuto, `diagnostico` todo correcto, susurro y `/en` funcionando con el programa instalado); el ejecutable, el instalador de Windows y la CI quedan pendientes (la CI corre al subir el repositorio).

## Preguntas abiertas

- ¿Los colores del bloque llegan puros a la captura bajo Proton (DXVK/VKD3D)? Lo decide la Fase 0.
- ¿`SendChatMessage` funciona desde el `Enter` del receptor en todos los canales que se quieren usar?
- En Windows, ¿quién hará las pruebas de la Fase 0 y dónde está instalado el juego?
- ¿Las respuestas se envían directamente o con confirmación por defecto?
