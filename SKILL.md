---
name: extraer-sprites-spectrum
description: Analiza una cinta de ZX Spectrum (.tzx, .tap, o un .zip que la contenga) o un snapshot (.z80, .sna, .szx) y extrae todos sus gráficos (sprites, tiles, fuentes, iconos, pantallas de carga) como PNG individuales, hojas y un índice con direcciones y formatos. Úsala cuando el usuario pase un juego de Spectrum y pida sacar, listar o analizar sus sprites o gráficos.
---

# Extraer sprites de un juego de ZX Spectrum

El método **no** adivina mirando la RAM a ojo. Carga la cinta en un emulador (SkoolKit), lleva el juego hasta la partida, registra qué instrucciones escriben en pantalla y qué leen, y sigue esa cadena hacia atrás hasta los datos estáticos. Solo entonces se visualiza, y únicamente en esas direcciones. Mirar a ojo la memoria entera gasta muchas llamadas y suele fallar: los gráficos pueden estar por columnas, intercalados con máscara, al revés o pre-desplazados.

Scripts en `scripts/` (Python 3, 48K). Ejecútalos con la ruta absoluta de la skill (`S=<carpeta de la skill>/scripts`).

## 0. Preparación

- Dependencias: `pip install --break-system-packages skoolkit pillow`. Hace falta SkoolKit ≥ 9 con extensión C; `drive.py` avisa si falta.
- Si pip instala en el directorio del usuario (`--user`, `~/.local`), `python3 -I` **no ve esos paquetes** y `tap2sna.py` puede quedar fuera del PATH (en `~/.local/bin`). En ese caso, quita `-I` o usa un entorno virtual, y lanza `tap2sna.py` por su ruta o con `python3 -c "import sys; from skoolkit.tap2sna import main; main(sys.argv[1:])" …`.
- Dónde trabajar: en un entorno donde puedas ver imágenes (las hojas y capturas se revisan a ojo). Si la cinta está en otra máquina, cópiala allí y, al terminar, devuelve el resultado junto al fichero de origen; para muchos ficheros, mejor un .zip.
- La cinta es un fichero no confiable: descomprímela en un directorio propio y vacío, y ejecuta los scripts que la leen con `python3 -I`.
- Para no gastar de más: sigue el orden de los pasos, mira pocas imágenes (combina varias capturas en una antes de leerlas) y no vuelvas a escanear la memoria entera si `sources.py` ya te ha dado las regiones.

## 1. Inspeccionar la cinta

```bash
python3 -I $S/zxtape.py juego.tzx --screens pantallas
```
Lista los bloques: cabeceras (nombre, dirección de carga), bloques turbo y bloques generalizados (0x19, que no se decodifican). Cualquier bloque de 6912 bytes es una SCREEN$ y se guarda como PNG; normalmente es la pantalla de carga, aunque a veces es un anuncio. Si la cinta trae varias caras, compáralas con `cmp`: a menudo solo cambian unos bytes de variables.

## 2. Simular la carga

```bash
tap2sna.py -c finish-tape=1 juego.tzx carga.z80
```
SkoolKit ejecuta el cargador real, turbos y protecciones incluidos, y deja la memoria tal como queda al terminar la cinta. Si falla (algunas protecciones raras), pide al usuario un snapshot `.z80` o `.sna` hecho en un emulador y empieza desde el paso 3 con él.

Ojo: al terminar la cinta el PC puede estar todavía dentro del cargador (por ejemplo, Monty on the Run salta al juego mediante una dirección de retorno que el propio bloque escribe en la pila). No lo analices: basta con seguir ejecutando en el paso 3.

## 3. Llevar el juego hasta la partida

```bash
python3 $S/drive.py carga.z80 run "wait:150,shot:01,key:SPACE:60,wait:200,shot:02"
```
Pasos: `wait:N` (fotogramas de 1/50 s), `key:K+K:N`, `hold:K`, `release[:K]`, `poke:ADDR:VAL`, `shot:NOMBRE` (PNG de la pantalla), `save:NOMBRE` (.z80 para retomar), `dump:NOMBRE` (imagen de 64 KB) y `probe:N:NOMBRE` (paso 4). Teclas: `A-Z 0-9 ENTER SPACE CAPS SYM`; con `--kempston`, también `J_LEFT J_RIGHT J_UP J_DOWN J_FIRE`.

- Haz capturas y combínalas en una sola imagen antes de mirarlas. Itera con pocos pasos.
- **Menús con música del beeper**: suelen tener las interrupciones desactivadas y solo leen el teclado entre nota y nota. Mantén cada tecla 50–100 fotogramas. Si aun así no responde, busca la variable de la opción (desensambla el bucle del menú, véase el paso 6) y ponla con `poke`.
- **No mantengas pulsadas las teclas de movimiento en el menú**: suelen mover el cursor. Púlsalas cuando ya haya empezado la partida.
- Detección de Kempston: sin `--kempston` el puerto 31 devuelve 0xFF, que equivale a que no hay joystick. Algunos juegos usan entonces teclado y otros no; prueba ambas opciones si no responde.
- Cuando estés en la partida, guarda el estado: `save:juego,dump:mem`. `mem.bin` (64 KB) es la imagen que se usa para visualizar y exportar. Al estar volcada ya en la partida, los gráficos que se descomprimen al arrancar también están dentro.

## 4. Sondear qué se dibuja y de dónde sale

```bash
python3 $S/drive.py run/juego.z80 run "hold:P,probe:300:p1"
python3 -I $S/sources.py run/p1.pkl
```
`probe` ejecuta N fotogramas en el simulador Python registrando cada lectura y escritura por instrucción (unos 0,5 s por cada 100 fotogramas). Para cada instrucción que escribe en el bitmap de pantalla, `sources.py` recoge lo que leen las instrucciones justo anteriores. Si una región leída se ha escrito también durante el sondeo (un buffer de pre-desplazamiento o una copia de trabajo), sigue hasta quien la escribe. Las regiones marcadas **STATIC** son las fuentes: gráficos, aunque también tablas.

- Haz **varios sondeos**: uno en plena partida con el protagonista moviéndose (sprites), otro que incluya el **arranque o un cambio de habitación** (tiles, marcador, fuente) y otro en cada pantalla especial (menús de objetos, intro, game over). Para el de arranque, empieza el sondeo antes de pulsar el inicio: `poke:...,hold:SPACE,probe:600:arranque`.
- `--window N` (32 por defecto) indica cuántos bytes hacia atrás se busca la lectura dentro de la rutina; súbelo si una cadena se corta en un BUFFER sin escritor útil. `--depth` controla los niveles de buffer.
- `--stack`: algunos juegos pintan con `POP` (SP apuntando a los gráficos). Por defecto se descartan los accesos cerca de SP, porque son ruido de PUSH/RET/interrupciones; con esta opción se incluyen.
- Ignora las regiones STATIC pequeñas que caen dentro del propio código (código automodificable, lecturas de operandos).
- `--pc 33139,33209`: muestra exactamente qué rangos leyó cada instrucción (p. ej. el `LD A,(DE)` de la pasada de máscara y el de la pasada de gráfico). Es la forma más barata de saber dónde empieza cada frame y dónde está su máscara, sin desensamblar.
- Si la cadena acaba en un BUFFER grande con paso de 256 bytes (0x6800, 0x6900…), el juego compone la escena en una **pantalla oculta** y la copia después; sigue a quien escribe ese buffer.

## 5. Confirmar el formato y la extensión de cada región

Pon la rejilla en la dirección inicial (redondea hacia abajo, p. ej. a un múltiplo de 0x100 o al tamaño del elemento) con el formato más probable:
```bash
python3 -I $S/view.py grid run/mem.bin 0x6000 128 g.png --fmt cols --w 2 --h 16
python3 -I $S/view.py strips run/mem.bin 24576 28672 s.png --w 2    # exploración en bruto
```
Formatos (`--w` = ancho en bytes, `--h` = alto en píxeles):
- `rows`: fila a fila (lo más común; tiles 8×8 = `--w 1 --h 8`).
- `cols`: columna a columna (Monty on the Run: 16 bytes de la columna izquierda y luego los de la derecha).
- `cells`: celdas de 8×8 en orden de lectura (iconos de 16×16 hechos con 4 caracteres; animaciones grandes).
- `cellcols`: celdas de 8×8 columna a columna.
- `--mask ib|ia|bb|ba`: máscara intercalada antes o después de cada byte, o en bloque antes o después (el gris marca la zona opaca).
- `--flip`: filas guardadas de abajo arriba. `--stride`: separación entre elementos si no coincide con su tamaño.

Cómo saber si el formato es el bueno: los sprites salen nítidos y en ciclos de animación (de 4 u 8 frames casi siempre). Si se ven rayados o con "ruido" regular, prueba otro ancho, `cols`, la máscara o el orden de celdas. Desplaza la rejilla hasta que aparezca basura para fijar dónde acaba el banco.

### Bancos con máscara y alturas variables (`segment.py`)

Hay juegos (Jack the Nipper, de Gremlin) que guardan cada animación como un bloque `[g0 … gN-1][m0 … mN-1]`: primero todos los gráficos y después todas las máscaras. El número de frames y la altura cambian de un objeto a otro, así que una rejilla de paso fijo se desalinea. Se nota cuando un frame sale bien y el siguiente sale como una mancha, o cuando las máscaras aparecen como si fueran gráficos.

```bash
python3 -I $S/segment.py run/mem.bin 0xE000 0xEC40 --w 2 --heights 24/16 -o bA.json
python3 -I $S/segment.py run/mem.bin 0xEC40 0xFF00 --w 3 --heights 24/32/40 --frames 4/2/1 --resync 256 -o bB.json
python3 -I $S/view.py blocks run/mem.bin bA.json - bA.png --flip
```
- La prueba: en un par gráfico/máscara bien alineado, `gráfico AND máscara == 0` en todos los bytes (con bit 1 = transparente). Elige, en cada posición, la opción que encadena más bloques válidos; si empatan, la primera del orden indicado. Para fijar la altura y el número de frames, usa como referencia lo que leyó el sondeo (`sources.py --pc`).
- Pueden pasar la prueba dos combinaciones del mismo tamaño (24×40 con 2 frames y 24×20 con 4). Mira la hoja y, si hace falta, reordena `--heights` o `--frames`.
- `--resync N`: cuando nada encaja, busca el siguiente bloque válido y deja el hueco como `gap`. Suele tratarse de frames sin máscara: si el hueco mide un múltiplo exacto de un frame (W×h), conviértelo en entradas `{"addr", "w", "h", "n": 0}`.
- La prueba es simétrica: un bloque `[m][g]` también la pasa leído como `[g][m]` (y se ve invertido). El orden se decide con `sources.py --pc` o mirando la hoja; si las máscaras van delante, usa `--mask-first`.
- En los huecos, la resincronización prefiere, por este orden: la cadena más larga, un hueco que sea un número entero de frames (W×h), un número entero de filas y la dirección más baja.
- Para juegos que dibujan de abajo arriba (`DEC H` en la rutina), usa `--flip` al ver y `"flip": true` al exportar.
- Sprites que solo miran hacia un lado: si la rutina pasa cada byte por una tabla de 256 bytes (`LD E,A / LD A,(DE)` con D fijo), esa tabla invierte los bits para voltear al vuelo. La tabla no es un gráfico y se extrae una sola orientación.

## 6. Leer el código cuando haga falta

```bash
sna2skool.py -o 0 -s 45380 -e 45440 run/mem.bin
```
- Con una imagen de 64 KB, pasa siempre `-o 0`; si no, desplaza las direcciones.
- **Si existe un `.ctl` con el mismo nombre que el `.bin`, `sna2skool` lo carga solo** y puede ocultar el desensamblado: no generes `.ctl` con ese nombre.
- Qué buscar en la rutina de dibujo: `LD A,(DE)`/`XOR (HL)`/`OR`/`AND` con `INC H` o `DEC H` (paso de fila en pantalla), contadores B=8/16 y `ADD HL,HL` sobre un índice (tamaño del frame). La dirección base suele aparecer como `LD DE,nnnn` o `LD IX,nnnn` con `ADD`. Los atributos se escriben en 22528–23295 (color fijo, por habitación o por enemigo).

## 7. Exportar

Escribe un `spec.json` con lo confirmado y ejecuta `python3 -I $S/export.py spec.json SALIDA`:
```json
{"title": "Juego (Editor, año)", "memory": "run/mem.bin", "tape": "juego.tzx",
 "sets": [
  {"name": "sprites", "addr": 24576, "count": 288, "fmt": "cols", "w": 2, "h": 16, "per_row": 16, "scale": 3},
  {"name": "tiles",   "addr": 56320, "count": 119, "fmt": "rows", "w": 1, "h": 8, "per_row": 20, "scale": 4},
  {"name": "fuente",  "addr": 47784, "count": 96,  "fmt": "rows", "w": 1, "h": 8, "first": 32, "scale": 4},
  {"name": "kit",     "addr": 37848, "count": 22,  "fmt": "cells", "w": 2, "h": 16, "per_row": 11, "scale": 4}
 ]}
```
Para un banco con máscara, el set lleva la lista de bloques en vez de `addr`/`count`: `{"name": "personajes", "blocks": "bloques.json", "flip": true, "per_row": 12, "scale": 3}`. Sus PNG salen en RGBA: tinta blanca, negro donde la máscara es opaca y transparente el resto.

Las rutas son relativas al spec. Genera `SALIDA/<set>/<set>_NNN.png` (tinta blanca sobre fondo transparente, a tamaño original), `hoja_<set>.png` (rejilla numerada y ampliada), `indice.json` y las pantallas de carga. `labels` permite nombres propios por elemento.

Revisa las hojas (combínalas en una imagen) y añade un `LEEME.md` con una tabla: conjunto, dirección decimal y hexadecimal, cantidad, tamaño, formato en memoria y notas (de qué grupo es cada personaje, cómo se colorea, curiosidades del cargador). Entrega el resultado junto al fichero de origen, en una carpeta `<Juego>_sprites`, y enseña al usuario la hoja principal.

## Tests (si cambias los scripts)

Antes y después de tocar `scripts/`, ejecuta `cd tests && python3 -m unittest`. Si las cintas están disponibles (`ZX_TAPES=carpeta`), corre también la regresión sobre Monty on the Run, Jack the Nipper y Green Beret. Si un cambio altera la salida a propósito, revisa las hojas y regenera `tests/golden.json` con `tests/make_golden.py`. Todo está explicado en `tests/README.md`.

## Notas

- **Color**: los gráficos del Spectrum son monocromos; el color lo ponen los atributos (por habitación, por enemigo o fijo en código). Explícalo y, si el usuario quiere versiones en color, sacar las paletas exige descifrar las definiciones de habitaciones y enemigos: es una tarea aparte que conviene presupuestar antes de hacerla.
- Si el sondeo no encuentra escritores en pantalla, el juego puede usar una pantalla oculta (128K, página 7) o un buffer que se vuelca con LDIR. En el segundo caso la cadena aparece como BUFFER, así que sube `--depth`. 128K no está soportado: en ese caso, avísalo.
- Los gráficos tienen copyright de sus autores: sirven de referencia y estudio. Si el usuario los quiere para un juego propio, recuérdale que no pueden ir en algo que se publique.
