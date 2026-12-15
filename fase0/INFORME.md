# Informe Fase 0

Rellenar una sección por sistema.

## Linux (Proton)

- Fecha: 2026-12-15
- Sesión gráfica: x11 (detectado automáticamente el 2026-12-15, xdotool instalado)
- Carpeta del juego: `/media/yusney/store/battle.net/World of Warcraft/_forever_` (cliente esES, versión 1.60.1.71427 según .build.info)
- Versión / build / interfaz (prueba 1): 1.60.1 · build 71427 (Dec 10 2026) · interfaz 16001 ✅
- `/chatlog` crea `WoWChatLog.txt` (prueba 2): ⚠️ sí, pero con búfer. Ruta: `Logs/WoWChatLog.txt`. Se crea vacío al activar el registro (13:18:15) y quedó en 0 bytes hasta cerrar el juego. Al cerrar (13:23:41) volcó 2583 bytes / 43 líneas con todo lo ocurrido desde 13:18. El `/chatlog` de apagado no volcó nada y el registro siguió (hay líneas hasta 13:23:39). Hipótesis: búfer de unos 4 KB que solo se escribe al llenarse o al cerrar. Formato: UTF-8 con CRLF, la `ñ` llega bien (`303 261`).
- Muestras (prueba 3):
  ```
  12/15 13:19:40.472  Don Duque dice: hola prueba uno (decir)
  12/15 13:20:27.783  Para Don Duque: prueba susurro ñ.
  12/15 13:20:28.148  Don Duque te susurra: prueba susurro ñ.
  12/15 13:20:34.078  |Hchannel:GUILD|h[Hermandad]|h Pitufino Lara: Buenass, espero q lleveis buena mañana todoss
  12/15 13:20:49.822  |Hchannel:GUILD|h[Hermandad]|h Don Duque: hola 
  12/15 13:18:15.500  Fictizius Junior se ha desconectado.
  12/15 13:23:35.221  Recibes botín: Siluro mostacherizo crudo
  ```
  Faltan: grupo, banda, gritar y canales numerados.
- `BABELPROBE-ADDMESSAGE` aparece en el log (prueba 4): ❌ no. Lo que imprimen los addons con `AddMessage` no llega al log (`/en` desde el juego no es posible por esta vía).
- xdotool ASCII (prueba 5): sí / no
- xdotool no ASCII, bytes recibidos (prueba 5):
- Con texto a medias (prueba 6):
- Nota: TranslateForever está instalado y activo (añade `[ES]` a los mensajes). Se quitará: BabelForever lo sustituye.
- Captura de píxeles (prueba 7): ✅ ventana en (1920, 26) (segundo monitor), celda 4 px, colores de calibración exactos (0/255, sin alteración por Proton/DXVK), 22,1 capturas/s, 1326/1327 tramas válidas (99,9 %; 1 rechazada por CRC), 0 secuencias perdidas de 380, texto `Hola ñ áéíóú ¿¡ test 123` idéntico.
- Pegado con acentos (prueba 8): ✅ xclip + xdotool (`Ctrl+V`, `Enter`) en el receptor invisible: 34 bytes idénticos al UTF-8 esperado (`ñ` = 195 177, `¿` = 194 191). El receptor toma el foco y lo suelta bien.
- SendChatMessage desde el receptor (prueba 9): 1.er intento sin envío: el EditBox convierte cada `|` pegado en `||` (bytes `124 124`), así que el patrón no coincidió. Corregido deshaciendo el escape. WHISPER ✅ (2.º intento: `SendChatMessage` desde el `Enter` del receptor, susurro a uno mismo recibido con `ñ á` intactas). GUILD / PARTY: sin probar.

## Windows

- Fecha:
- Quién prueba:
- Carpeta del juego:
- Versión / build / interfaz (prueba 1):
- `/chatlog` crea `WoWChatLog.txt` (prueba 2): sí / no · ruta:
- Muestras (prueba 3):
  ```
  ```
- `BABELPROBE-ADDMESSAGE` aparece en el log (prueba 4): sí / no
- SendInput ASCII (prueba 5): sí / no
- SendInput no ASCII, bytes recibidos (prueba 5):
- Con texto a medias (prueba 6):

## Decisión

- ¿Sigue el diseño? Linux: sí, con PRD v2 (píxeles + portapapeles). `/chatlog` descartado por el búfer; captura de píxeles, pegado UTF-8 y envío de susurros verificados el 2026-12-15. Pendiente: Windows, y GUILD/PARTY si se quieren.
