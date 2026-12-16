# BabelForever

Traductor de chat para **WoW Forever**. Lo que otros jugadores te escriben en inglés aparece en español en el chat del juego, y tú respondes en español con `/en` para que les llegue en inglés.

Funciona en **Linux con X11**. Windows todavía no está disponible.

## Instalación rápida (unos 10 minutos)

1. **Instala los requisitos** (una sola vez):
   ```bash
   sudo apt install python3 python3-pil python3-tk xdotool xclip
   ```
2. **Consigue tu clave de Groq** (gratis):
   1. Entra en <https://console.groq.com> y crea una cuenta.
   2. Ve a **API Keys** → **Create API Key** y copia la clave (empieza por `gsk_`).
   3. Guárdala: Groq solo la muestra una vez. No la compartas con nadie.
3. **Ejecuta el instalador** desde la carpeta de BabelForever:
   ```bash
   ./instalar.sh
   ```
   Busca solo la carpeta del juego. Si no la encuentra, indícala tú (la que termina en `_forever_`):
   ```bash
   ./instalar.sh --juego "/ruta/a/World of Warcraft/_forever_"
   ```
4. **Pega tu clave** en el archivo `~/.config/babelforever/config.toml`, en la línea `key = ""`:
   ```toml
   key = "gsk_tu_clave_aquí"
   ```
5. **Comprueba que todo está bien**:
   ```bash
   babelforever diagnostico
   ```
   Si todo sale con ✓, ya puedes jugar. Si algo sale con ✗, la misma línea te dice cómo arreglarlo.

## Cómo se usa

1. Abre **BabelForever** desde el menú de aplicaciones (o escribe `babelforever` en una terminal).
2. Abre el juego. En la pantalla de personajes, botón **AddOns**, comprueba que **BabelForever** está activado.
3. Juega con normalidad. Para que las traducciones lleguen, el programa tiene que estar abierto.

### Leer en español

Los susurros, el grupo y la banda en inglés (o en portugués, francés, alemán, ruso, italiano… el idioma se detecta solo) aparecen así en tu chat:

```
[ES] [Susurro] Kara: ¿Vienes a la mazmorra?
```

Solo tú ves esas líneas. Los mensajes que ya están en español no se traducen.

### Responder en inglés

| Para responder en… | Escribe |
| --- | --- |
| el último susurro | `/en vale, voy` |
| el grupo | `/en p vale, voy` |
| la banda | `/en b vale, voy` |
| la hermandad | `/en g vale, voy` |

Para responder en otro idioma, cambia `/en` por el comando de ese idioma. Funciona igual con `g`, `p` y `b`:

| Idioma | Comando | Ejemplo |
| --- | --- | --- |
| Inglés | `/en` | `/en vale, voy` |
| Portugués | `/pt` | `/pt p vale, voy` |
| Francés | `/fr` | `/fr vale, voy` |
| Alemán | `/de` | `/de b pull en 5` |
| Ruso | `/ru` | `/ru gracias` |
| Italiano | `/it` | `/it gracias` |

Si prefieres revisar la traducción antes de enviarla, escribe `/babel confirmar`. Cada respuesta te aparecerá primero en el chat y la envías con `/si`. Vuelve a escribir `/babel confirmar` para desactivarlo.

### La barra encima del chat

| Botón | Qué hace |
| --- | --- |
| **Susurros**, **Grupo**, **Banda** | Activa (verde) o desactiva (gris) la traducción de ese canal. |
| **Frases** | Abre frases rápidas (Listo, Sin maná, Gracias…). Al hacer clic se envían en inglés al grupo o a la banda al momento (ya vienen traducidas). |

## Opciones del instalador

| Opción | Qué hace |
| --- | --- |
| `--juego <carpeta>` | Usa esa carpeta del juego en vez de buscarla. |
| `--servicio` | Abre BabelForever solo cada vez que inicias sesión. Ejecútalo desde el escritorio, no por SSH. |

Para **actualizar**, ejecuta `./instalar.sh` otra vez. Tu configuración y tu clave no se tocan.

## Si algo no funciona

Empieza siempre por `babelforever diagnostico`. Además:

| Problema | Solución |
| --- | --- |
| Las traducciones no llegan | Comprueba que el programa está abierto. Si estuvo cerrado, el addon espera un minuto antes de volver a intentarlo. |
| La primera traducción tarda mucho | Mismo motivo: abre el programa **antes** de entrar al juego. |
| `/en` no responde | Reinicia el juego (con `/reload` a veces no se cargan los archivos nuevos del addon). |
| «Wayland no está admitido» | En la pantalla de inicio de sesión, elige la sesión **Xorg** o **X11**. |
| Error de la API (HTTP 401) | La clave está mal copiada. Vuelve a pegarla en `config.toml`. |
| Error de la API (HTTP 429) o «límite de uso alcanzado» | Llegaste al límite gratuito de Groq. El programa ya usa dos modelos de reserva cuando el principal se agota (unas 300 traducciones al día en total); si se agotan todos, espera un rato o desactiva **Banda** en la barra. |

## Privacidad

- Tu clave de Groq solo se guarda en `~/.config/babelforever/config.toml`, un archivo que solo tú puedes leer. El programa nunca la muestra.
- La cuenta gratis de Groq permite unas 100 traducciones al día por modelo. BabelForever usa `gpt-oss-20b` y, cuando se agota, `gpt-oss-120b` y `qwen3.8-27b` (se cambian en `fallback_models` dentro de `config.toml`).
- A Groq solo se envía el texto que hay que traducir. Los mensajes en español no se envían.

## Límites conocidos

- Solo Linux con X11. Windows y Wayland todavía no funcionan.
- Durante un combate contra un jefe, el juego puede bloquear los mensajes que envían los addons (`/en` y **Frases**).
- El addon toma el teclado un instante para recibir cada traducción. Nunca lo hace mientras escribes en el chat, estás en combate o te mueves: espera a que termines.

## Para desarrolladores

```bash
python3 -m unittest discover -s tests/python    # programa
nvim -l tests/lua/test_protocol.lua             # addon: protocolo
nvim -l tests/lua/test_receiver.lua             # addon: receptor, /en, barra, frases
bash tests/sh/test_instalar.sh                  # instalador
```

El diseño completo está en [PRD.md](PRD.md).
