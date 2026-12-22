# BabelForever

Traductor de chat para **WoW Forever**. Lo que otros jugadores te escriben en inglés aparece al momento en español, en subtítulos encima del juego, y tú respondes en español con `/en` para que les llegue en inglés.

Funciona en **Linux con X11** y en **Windows 10 u 11** (la versión de Windows está en pruebas).

## Clave de Groq (gratis, en los dos sistemas)

1. Entra en <https://console.groq.com> y crea una cuenta.
2. Ve a **API Keys** → **Create API Key** y copia la clave (empieza por `gsk_`).
3. Guárdala: Groq solo la muestra una vez. No la compartas con nadie.

## Instalación en Windows (unos 10 minutos)

1. **Descarga** `BabelForever-windows.zip` de la página **Releases** de este repositorio y descomprímelo (clic derecho → **Extraer todo**).
2. **Ejecuta el instalador**: abre la carpeta descomprimida, haz clic derecho sobre `instalar.ps1` → **Ejecutar con PowerShell**. Busca solo la carpeta del juego. Si no la encuentra, abre PowerShell en esa carpeta e indícala tú (la que termina en `_forever_`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File instalar.ps1 -Juego "C:\ruta\World of Warcraft\_forever_"
   ```
3. **Pega tu clave** en `%APPDATA%\babelforever\config.toml` (escribe esa ruta en la barra del Explorador de archivos y abre el archivo con el Bloc de notas), en la línea `key = ""`.
4. **Comprueba que todo está bien** en PowerShell:
   ```powershell
   & "$env:LOCALAPPDATA\BabelForever\babelforever-consola.exe" diagnostico
   ```
5. Abre **BabelForever** desde el menú Inicio.

**Si Windows avisa de que el programa no es seguro** («Windows protegió su PC» o el antivirus): ocurre porque el programa captura una zona de la pantalla y pulsa `Ctrl+V`, y no está firmado. Pulsa **Más información** → **Ejecutar de todas formas**. Si prefieres no usar el `.exe`, puedes ejecutarlo con Python 3.11 o más nuevo desde el código fuente:

```powershell
cd C:\ruta\BabelForever        # la carpeta del código fuente descargado
py -m pip install pillow
$env:PYTHONPATH = "app"; py -m babelforever
```

| Opción de `instalar.ps1` | Qué hace |
| --- | --- |
| `-Juego <carpeta>` | Usa esa carpeta del juego en vez de buscarla. |
| `-Inicio` | Abre BabelForever solo cada vez que inicias sesión en Windows. |

Para **actualizar**, descarga el zip nuevo y ejecuta `instalar.ps1` otra vez (con BabelForever cerrado). Tu configuración y tu clave no se tocan.

## Instalación en Linux (unos 10 minutos)

1. **Instala los requisitos** (una sola vez):
   ```bash
   sudo apt install python3 python3-pil python3-tk xdotool xclip
   ```
2. **Ejecuta el instalador** desde la carpeta de BabelForever:
   ```bash
   ./instalar.sh
   ```
   Busca solo la carpeta del juego. Si no la encuentra, indícala tú (la que termina en `_forever_`):
   ```bash
   ./instalar.sh --juego "/ruta/a/World of Warcraft/_forever_"
   ```
3. **Pega tu clave** en el archivo `~/.config/babelforever/config.toml`, en la línea `key = ""`:
   ```toml
   key = "gsk_tu_clave_aquí"
   ```
4. **Comprueba que todo está bien**:
   ```bash
   babelforever diagnostico
   ```
   Si todo sale con ✓, ya puedes jugar. Si algo sale con ✗, la misma línea te dice cómo arreglarlo.

## Cómo se usa

1. Abre **BabelForever** desde el menú de aplicaciones o el menú Inicio (en Linux también con `babelforever` en una terminal). Ábrelo **una sola vez**: si hay dos abiertos, las traducciones llegan dobles.
2. Abre el juego. En la pantalla de personajes, botón **AddOns**, comprueba que **BabelForever** está activado.
3. Juega con normalidad. Para que las traducciones lleguen, el programa tiene que estar abierto.

### Leer en español: subtítulos encima del juego

Los susurros, el grupo y la banda en inglés (o en portugués, francés, alemán, ruso, italiano… el idioma se detecta solo) aparecen al momento en un recuadro oscuro, parecido al chat, encima del juego, aunque estés peleando o caminando:

```
[Grupo] Kara: ¿vas a venir a la mazmorra?
```

- Solo tú la ves. Los mensajes que ya están en español no se traducen.
- Muestra las 8 últimas traducciones. Se esconde solo cuando pasan 30 segundos sin mensajes nuevos, y vuelve a aparecer con el siguiente.
- Si ya lo leíste, ciérralo con la **✕** de la esquina; con el siguiente mensaje vuelve a aparecer, solo con lo nuevo.
- Abajo, en gris, dice cuántas traducciones te quedan hoy (lo informa Groq; los modelos de reserva se suman cuando se usan por primera vez). En la barra de abajo de la ventana del programa sale lo que le queda a cada modelo: «sin usar» si todavía no se ha usado desde que abriste el programa, y «en pausa» si llegó a su límite.
- **Historial:** abajo a la derecha del cuadro, muestra las últimas 30 traducciones (aunque ya se hayan escondido); **Volver** regresa a lo normal y **Limpiar**, a su lado, borra el historial. Cuando el cuadro está escondido queda una pestañita «Historial» en su lugar para abrirlo.
- Va pegado al juego: si mueves la ventana del juego, el recuadro se mueve con ella.
- Arrástralo con el ratón para cambiarlo de sitio; lo recuerda.
- No toma el teclado: puedes seguir jugando.
- También quedan todas en la ventana de BabelForever.
- Para quitarlo, pon `subtitles = false` en `config.toml` y vuelve a abrir el programa (las traducciones seguirán en la ventana del programa).
- Necesita el juego en modo **ventana** o **ventana completa**.

### Responder en inglés

| Para responder en… | Escribe |
| --- | --- |
| el último susurro | `/en vale, voy` |
| el grupo | `/en p vale, voy` |
| la banda | `/en b vale, voy` |
| la hermandad | `/en g vale, voy` |

Más rápido: al lado de cada mensaje en otro idioma aparece **[responder]** en celeste. Haz clic y el chat se abre con el comando listo (`/en` a esa persona, `/en p`, `/en b` o `/en g`); solo escribes tu respuesta en español. En un grupo del buscador de mazmorras, `/en p` va al chat de ese grupo.

Para responder en otro idioma, cambia `/en` por el comando de ese idioma. Funciona igual con `g`, `p` y `b`:

| Idioma | Comando | Ejemplo |
| --- | --- | --- |
| Inglés | `/en` | `/en vale, voy` |
| Portugués | `/pt` | `/pt p vale, voy` |
| Francés | `/fr` | `/fr vale, voy` |
| Alemán | `/de` | `/de b pull en 5` |
| Ruso | `/ru` | `/ru gracias` |
| Italiano | `/it` | `/it gracias` |
| Español | `/es` | `/es thanks, coming` |

`/es` sirve si otra persona usa tu computadora y escribe en otro idioma: traduce su texto al español antes de enviarlo.

Si prefieres revisar la traducción antes de enviarla, escribe `/babel confirmar`. Cada respuesta te aparecerá primero en el chat y la envías con `/si`. Vuelve a escribir `/babel confirmar` para desactivarlo.

### La barra encima del chat

| Botón | Qué hace |
| --- | --- |
| **Susurros**, **Grupo**, **Banda**, **Hermandad** | Activa (verde) o desactiva (gris) la traducción de ese canal. **Grupo** incluye el grupo del buscador de mazmorras. **Hermandad** (también el canal de oficiales) viene apagada: actívala si en tu hermandad hablan otros idiomas. |
| **Frases** | Abre frases rápidas (Listo, Sin maná, Gracias…). Al hacer clic, la frase se envía en inglés. Arriba del panel, **Enviar a** dice a dónde: **Auto** (viene marcado) la manda a tu banda o grupo, y si no estás en ninguno no envía nada y te avisa. Si quieres otro destino, toca **Grupo**, **Banda**, **Hermandad**, **Susurro** (a la última persona que te susurró, con su nombre) o **Decir** antes de la frase. Lo que elijas queda guardado (también al salir del juego) hasta que toques otro; el amarillo marca a dónde va. |
| ⚙ (engranaje) | Abre la página de BabelForever en las opciones del juego (también está en **Esc > Opciones > AddOns > BabelForever**). |

### Opciones del addon

En **Esc > Opciones > AddOns > BabelForever** (o con el engranaje ⚙ de la barra) puedes:

- **Elegir el idioma de los mensajes:** español, inglés, portugués, francés, alemán, ruso o italiano. Sirve si otra persona usa tu computadora.
- **Elegir qué frases ves** en el panel **Frases**: desmarca las que no uses.
- **Agregar tus propias frases** (hasta 10): escríbelas en español y pulsa **Agregar**. Se traducen al inglés una sola vez (con el programa abierto) y la traducción queda guardada en el juego: después aparecen en el panel **Frases** y se envían al momento, sin gastar API. Con **Borrar** las quitas. Si escribes `%t` en una frase, al enviarla se cambia por el nombre de quien tienes seleccionado (por ejemplo «gracias, %t» sale como «thanks, Kara»); sin nadie seleccionado no se envía y te avisa.
- **Explicar abreviaturas:** las abreviaturas del chat (brb, oom, wts, lf2m, sfk, brd…) salen en celeste; al pasar el mouse por encima te dice qué significan en español. No usa la API. Se apaga desmarcando la casilla.

## Opciones del instalador de Linux

| Opción | Qué hace |
| --- | --- |
| `--juego <carpeta>` | Usa esa carpeta del juego en vez de buscarla. |
| `--servicio` | Abre BabelForever solo cada vez que inicias sesión. Ejecútalo desde el escritorio, no por SSH. |

Para **actualizar**, ejecuta `./instalar.sh` otra vez. Tu configuración y tu clave no se tocan.

## Si algo no funciona

Empieza siempre por el diagnóstico (en Windows, si la ventana muestra un error, los detalles están en `%APPDATA%\babelforever\babelforever.log`): `babelforever diagnostico` en Linux, `babelforever-consola.exe diagnostico` en Windows. Además:

| Problema | Solución |
| --- | --- |
| Las traducciones no llegan | Comprueba que el programa está abierto. Si estuvo cerrado, el addon espera un minuto antes de volver a intentarlo. |
| La primera traducción tarda mucho | Mismo motivo: abre el programa **antes** de entrar al juego. |
| `/en` no responde | Reinicia el juego (con `/reload` a veces no se cargan los archivos nuevos del addon). |
| «Wayland no está admitido» | En la pantalla de inicio de sesión, elige la sesión **Xorg** o **X11**. |
| Windows: el instalador dice «acceso denegado» | El juego está en *Archivos de programa*: abre PowerShell **como administrador** y ejecuta allí `instalar.ps1`. |
| Windows: «la ejecución de scripts está deshabilitada» | Ejecuta el instalador así: `powershell -ExecutionPolicy Bypass -File instalar.ps1`. |
| Windows: no llega ninguna traducción | Juega en modo **ventana** o **ventana completa**, no en pantalla completa exclusiva. |
| Error de la API (HTTP 401) | La clave está mal copiada. Vuelve a pegarla en `config.toml`. |
| Error de la API (HTTP 429) o «límite de uso alcanzado» | Llegaste al límite gratuito de Groq. El programa ya usa dos modelos de reserva cuando el principal se agota (unas 300 traducciones al día en total); si se agotan todos, espera un rato o desactiva **Banda** en la barra. |

## Privacidad

- Tu clave de Groq solo se guarda en `~/.config/babelforever/config.toml` (Linux, un archivo que solo tú puedes leer) o en `%APPDATA%\babelforever\config.toml` (Windows, dentro de tu usuario). El programa nunca la muestra.
- La cuenta gratis de Groq permite unas 100 traducciones al día por modelo. BabelForever usa `gpt-oss-20b` y, cuando se agota, `gpt-oss-120b` y `qwen3.8-27b` (se cambian en `fallback_models` dentro de `config.toml`).
- A Groq solo se envía el texto que hay que traducir. Los mensajes en español no se envían.

## Límites conocidos

- Linux con X11 y Windows. Wayland todavía no funciona. La versión de Windows aún no se ha probado con el juego.
- Durante un combate contra un jefe, el juego puede bloquear los mensajes que envían los addons (`/en` y **Frases**).
- Para enviar tus respuestas (`/en`…) y traducir tus frases, el addon toma el teclado un instante. Nunca lo hace mientras escribes en el chat. Justo después de un `/en` lo toma aunque estés en combate o moviéndote, como mucho 2 segundos, para que la respuesta salga al momento; si en ese tiempo no llega la traducción, espera a que estés tranquilo. Cualquier tecla que pulses le quita el teclado al instante (esa tecla se pierde: vuelve a pulsarla).

## Para desarrolladores

```bash
python3 -m unittest discover -s tests/python    # programa
nvim -l tests/lua/test_protocol.lua             # addon: protocolo
nvim -l tests/lua/test_receiver.lua             # addon: receptor, /en, barra, frases
bash tests/sh/test_instalar.sh                  # instalador de Linux
```

En Windows (PowerShell), el ejecutable y la prueba del instalador:

```powershell
py -m pip install pillow pyinstaller
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1      # crea dist\BabelForever-windows.zip
powershell -ExecutionPolicy Bypass -File tests\ps\test_instalar.ps1
```

El diseño completo está en [PRD.md](PRD.md).
