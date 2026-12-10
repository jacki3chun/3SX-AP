# Guía de instalación de Street Fighter III 3rd Strike

Esta guía te lleva desde cero hasta jugar 3rd Strike en un multiworld de Archipelago. Toma unos 10 minutos.

## Qué necesitas

- **Tu propia copia del juego** de PlayStation 2: *Street Fighter III: 3rd Strike* o *Street Fighter Anniversary
  Collection*, como archivo `.iso` hecho a partir de tu disco. Este proyecto no incluye el juego.
- **Archipelago**, versión 0.6.4 o posterior. Descárgalo desde [archipelago.gg](https://archipelago.gg/tutorial/Archipelago/setup/en)
  e instálalo.
- **`3sx-ap-windows.zip`**, la descarga de 3SX-AP. Contiene el programa del juego, el mundo de Street Fighter para
  Archipelago y esta guía.
- Una PC con Windows. Se recomienda un control (los controles tipo Xbox funcionan sin configurar nada).

## Instalación (una sola vez)

### 1. Descomprime la descarga

Haz clic derecho en `3sx-ap-windows.zip` y elige **Extraer todo**. Pon la carpeta donde quieras, por ejemplo en el
Escritorio. Dentro encontrarás:

- `game`: el juego
- `sf3_third_strike.apworld`: agrega 3rd Strike a Archipelago
- `SETUP.md` / `SETUP_es.md`: esta guía en inglés y en español
- `source`: el código fuente (no lo necesitas para jugar)

### 2. Agrega 3rd Strike a Archipelago

Haz doble clic en `sf3_third_strike.apworld`. Archipelago lo instala.

Si el doble clic no funciona, copia el archivo a la carpeta `custom_worlds` dentro de la carpeta de Archipelago
(normalmente `C:\ProgramData\Archipelago\custom_worlds`).

Si el Archipelago Launcher estaba abierto, ciérralo y vuelve a abrirlo.

### 3. Abre el juego una vez

Abre la carpeta `game` y haz doble clic en `3sx.exe`.

- **Es posible que Windows muestre una advertencia** ("Windows protegió su PC") porque el programa no está firmado.
  Haz clic en **Más información** y luego en **Ejecutar de todas formas**.
- **La primera vez, el juego te pide tu copia de 3rd Strike.** Haz clic en **OK** (Aceptar), busca tu archivo `.iso`
  en la ventana que se abre y selecciónalo. El juego copia lo que necesita (puede tardar un minuto) y te avisa cuando
  termina. Esto pasa una sola vez: después puedes mover o borrar el `.iso`.

Si ves un error después de elegir el archivo, no es una copia válida de uno de los dos juegos compatibles. La ventana
se abre de nuevo para que elijas otro archivo.

Por ahora, cierra el juego.

### 4. Crea tu archivo de jugador

Archipelago necesita un pequeño archivo de opciones (un "YAML") por cada jugador.

1. Abre el **Archipelago Launcher** y haz clic en **Options Creator**.
2. Elige **Street Fighter III 3rd Strike**.
3. Escribe tu **nombre de jugador** (player name). Recuérdalo exactamente: lo necesitarás para conectarte.
4. Cambia las opciones que quieras. Las opciones por defecto son un buen comienzo: eliges cualquier personaje,
   empiezas con un solo botón de golpe fuerte y encuentras el resto de tus movimientos. En un multiworld grande
   (8 o más jugadores), considera bajar **Fight Requirement Scale** a 60-70; la página del juego explica cada opción
   con sugerencias.
5. Haz clic en **Export Options** y guarda el archivo.

Envía ese archivo a quien organiza la partida (el "host"). El host te devuelve una **dirección de servidor**, algo
como `archipelago.gg:38281`.

## Cómo jugar

1. Abre el **Archipelago Launcher** y haz clic en **Street Fighter III 3rd Strike Client**.
2. En la caja de arriba del cliente, escribe la dirección de servidor que te dio el host y haz clic en **Connect**.
3. Cuando te lo pida, escribe tu **nombre de jugador**, exactamente como en tu archivo de jugador.
4. Abre el juego (`game\3sx.exe`) y elige el modo **Arcade**.

Mantén el cliente abierto todo el tiempo que juegues: es lo que envía tu progreso a los demás y te trae tus objetos.

Los modos Versus, Training y los demás nunca se ven afectados. Si cierras el cliente, el juego vuelve a la normalidad.

### La cuadrícula de objetos y el tracker (opcional)

La columna a la derecha del cliente es tu cuadrícula de objetos: botones, movimientos especiales, Super Arts, EX,
mecánicas bloqueadas, personajes y peleas del Arcade. Naranja es encontrado, gris es todavía bloqueado, verde es una
pelea ganada. En el modo per_character, toca un personaje para ver sus movimientos.

Para un tracker completo, instala también **Universal Tracker**: descarga `tracker.apworld` de su
[página de releases](https://github.com/FarisTheAncient/Archipelago/releases) y haz doble clic, como con el apworld de
3rd Strike. El cliente agrega entonces una pestaña **Tracker** con todos los checks que puedes hacer con lo que tienes,
y marca en verde las peleas del Arcade que están en lógica. Nada más cambia: el cliente funciona igual sin él.

## Qué esperar en el juego

- **Empiezas con un solo botón de ataque.** Los otros botones, los movimientos especiales, los Super Arts, los
  movimientos EX y acciones como agarres, dashes y parries son objetos que tú u otros jugadores encuentran.
- **Los checks** son cosas que haces en el modo Arcade: ganar peleas y rounds, remates especiales, etapas de bonus,
  buenas calificaciones, combos y parries.
- **Los mensajes aparecen en la esquina superior derecha**: objetos que recibes, trampas, regalos y pistas.
- **Jugar mal sabotea a los demás:** cuando pierdes un round, quedas aturdido o recibes un Super Art, se envía una
  trampa a los demás jugadores cuyos juegos aceptan trampas (TrapLink). Por defecto nada te sabotea a ti; si activas las trampas para ti,
  se anuncian un segundo antes de activarse.
- **El objetivo** es terminar el modo Arcade (vencer a Gill), más lo que pidan las opciones.

## Comandos útiles del cliente

Escríbelos en la caja de abajo del cliente y presiona Enter:

- `/unlocks`: lo que has desbloqueado hasta ahora (la cuadrícula de objetos también lo muestra)
- `/goal`: qué tan cerca estás de tu objetivo
- `/moves Hugo`: los movimientos especiales de un personaje y cómo hacerlos
- `/explain Taunt`: qué hace un objeto (el cliente también explica cada tipo de objeto nuevo la primera
  vez que lo recibes)
- `/sound 120`: reproduce el sonido 120 del juego, para encontrar uno que te guste; `/itemsound 120` lo usa al
  recibir objetos y `/alertsound 120` para las trampas (`0` apaga el sonido)

## Si algo sale mal

- **"Connection refused" o no se conecta:** confirma la dirección del servidor con el host. Si el host está en tu
  misma PC, usa `localhost:38281` (con tu número de puerto).
- **"Invalid slot" o "name not found":** el nombre de jugador que escribiste no coincide con el de tu archivo de
  jugador. Las mayúsculas y minúsculas cuentan.
- **El cliente avisa de una diferencia de "protocol":** el juego, el mundo de 3rd Strike y la partida son de versiones
  distintas. Asegúrate de que todos usen el mismo `3sx-ap-windows.zip` y vuelve a instalar su
  `sf3_third_strike.apworld`.
- **El juego te sigue restringiendo después de dejar de jugar Archipelago:** abre el cliente y vuelve a cerrarlo. Si
  no funciona, presiona Windows + R, pega `%APPDATA%\CrowdedStreet\3SX\archipelago`, presiona Enter y borra
  `session.txt`.
- **Para reportar un problema:** incluye los registros (logs), por favor.
  - Registro del juego: presiona Windows + R, pega `%APPDATA%\CrowdedStreet\3SX\logs` y presiona Enter. Envía el
    archivo más reciente.
  - Registro del cliente: en la carpeta de Archipelago, abre `logs` y envía el archivo `SF3Client_...` más reciente.
