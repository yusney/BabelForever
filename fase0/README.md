# Fase 0 · Verificación

Objetivo: comprobar, antes de escribir el producto, que los dos canales del diseño funcionan en WoW Forever.
Anota todo en `INFORME.md`. Las pruebas 1 a 4 (`/chatlog`) ya se hicieron en Linux: `/chatlog` se descartó.
Las pruebas 7 a 9 verifican el diseño actual (PRD v2): píxeles para sacar texto y portapapeles para meterlo.

## Preparación

1. Copia la carpeta `BabelProbe` a `<carpeta del juego>/Interface/AddOns/`.
2. En la pantalla de personajes, botón **AddOns**: activa BabelProbe y marca **Cargar AddOns desactualizados**
   solo si BabelProbe aparece como desactualizado (el `.toc` declara 16001, sacado de los addons de Forever instalados).

## Pruebas (en el juego)

1. **Número de interfaz.** Escribe `/probe`. Copia la línea `version=... interfaz=...`.
   También sirve `/dump select(4, GetBuildInfo())`.
2. **El log del chat.** Escribe `/chatlog` (debe decir que el registro está activado).
   Busca `Logs/WoWChatLog.txt` dentro de la carpeta del juego y anota la ruta completa.
3. **Muestras reales.** Con el registro activo, consigue al menos una línea de: susurro recibido, susurro enviado,
   grupo, hermandad, decir, gritar y un canal numerado (General/Comercio). Copia las líneas tal cual del archivo.
4. **¿Los addons llegan al log?** Escribe `/probe` y busca `BABELPROBE-ADDMESSAGE` en `WoWChatLog.txt`.
5. **Teclas simuladas.**
   - Linux: `./linux/probar_teclas.sh` y haz clic en el juego durante la cuenta atrás.
   - Windows: `python windows\probar_teclas.py` y haz clic en el juego durante la cuenta atrás.
   - En el chat deben salir dos líneas `RECIBIDO`. Compara los `BYTES` de la segunda: `ñ` en UTF-8 es `195 177`.
6. **Escribiendo a la vez.** Repite la prueba 5 con la caja de chat abierta y texto a medias. Anota qué pasa.

## Pruebas del diseño con píxeles (PRD v2)

Desactiva TranslateForever: dibuja en la misma esquina.

7. **Captura de píxeles.** En el juego: `/probe pixel` (aparece un bloque de colores arriba a la izquierda).
   Linux: `python3 captura.py 60`. Windows: `python captura.py 60`. No muevas la ventana durante la prueba.
   Copia el resumen al informe. Al terminar: `/probe pixel off`.
8. **Pegado con acentos.** Linux: `./linux/pegar.sh` (no toques el teclado). Debe salir `RECIBIDO (receptor)` con
   `Hola ñ áéíóú ¿¡ pegado 123`. `ñ` en UTF-8 es `195 177`.
9. **Enviar desde el addon.** Linux: `./linux/pegar.sh WHISPER <tu personaje>`. Debe llegarte un susurro de ti mismo
   con `prueba BabelForever ñ á`. Repite con `GUILD x` y `PARTY x` solo si te parece bien escribir en esos canales.

## Cuidado

Las pruebas solo escriben comandos locales (`/probe`). No envían nada a otros jugadores.
