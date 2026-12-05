# zx-spriter

Extrae los gráficos de juegos de ZX Spectrum (sprites, tiles, fuentes, iconos y pantallas de carga) a partir de su cinta (`.tzx`, `.tap`) o de un snapshot (`.z80`, `.sna`, `.szx`). Genera PNG sueltos, hojas numeradas y un índice con la dirección y el formato de cada gráfico.

No busca gráficos mirando la memoria a ojo. Ejecuta el juego en un emulador ([SkoolKit](https://skoolkit.ca)), lo lleva hasta la partida pulsando teclas, registra qué instrucciones escriben en pantalla y qué leen, y sigue esa cadena hacia atrás (pantalla ← buffers ← datos estáticos) hasta los gráficos originales. Así encuentra sprites guardados por columnas, con máscara, al revés, en bancos de altura variable o pintados desde una pantalla oculta.

Es también una *skill* de Claude: `SKILL.md` describe el método paso a paso.

Página del proyecto, con el método, los datos de tres juegos y un juego propio: <https://joaquinsiabra.github.io/zx-spriter/> (fuente en `docs/`).

## Requisitos

```bash
python3 -m venv .venv && . .venv/bin/activate      # recomendado
pip install -r requirements.txt                    # skoolkit (con extensión C) y pillow
```
Si instalas con `pip --user` en vez de en un entorno virtual, `python3 -I` no ve los paquetes y `tap2sna.py` queda en `~/.local/bin` (añádelo al PATH). Los tests no dependen de nada de eso.

## Uso rápido

```bash
S=scripts
python3 -I $S/zxtape.py juego.tzx --screens pantallas            # 1. bloques de la cinta
tap2sna.py -c finish-tape=1 juego.tzx carga.z80                   # 2. simular la carga
python3 $S/drive.py carga.z80 run "wait:150,key:SPACE:60,wait:200,shot:juego,save:juego,dump:mem"   # 3. llegar a la partida
python3 $S/drive.py run/juego.z80 run "hold:P,probe:300:p1"       # 4. sondear
python3 -I $S/sources.py run/p1.pkl                               #    ¿de dónde salen los gráficos?
python3 -I $S/view.py grid run/mem.bin 0x6000 128 g.png --fmt cols --w 2 --h 16   # 5. confirmar el formato
python3 -I $S/segment.py run/mem.bin 0xE000 0xEC40 --w 2 --heights 24/16 -o b.json  # bancos con máscara
python3 -I $S/export.py spec.json salida                          # 6. exportar
```

| Script | Para qué |
|---|---|
| `zxtape.py` | lista y vuelca los bloques TZX/TAP y renderiza las SCREEN$ |
| `drive.py` | ejecuta un snapshot con guion de teclas, `poke`, capturas, volcados y sondeo de memoria |
| `sources.py` | analiza el sondeo: escritores de pantalla → buffers → regiones estáticas; `--pc`, `--stack` |
| `view.py` | rejillas (`rows`, `cols`, `cells`, `cellcols`, máscaras, `flip`), tiras en bruto y bloques |
| `segment.py` | separa bancos de sprites con máscara de alto y número de frames variables |
| `export.py` | exporta desde un `spec.json` los PNG, las hojas, `indice.json` y las pantallas |

## Tests

```bash
cd tests && python3 -m unittest -v
```
Hay 18 tests funcionales con datos sintéticos (incluido un programa Z80 mínimo de principio a fin) y 3 de regresión sobre juegos reales (Monty on the Run, Jack the Nipper y Green Beret) que se comparan con `tests/golden.json`. Los de regresión necesitan las cintas, que no están en el repositorio. Todo se explica en [`tests/README.md`](tests/README.md). GitHub Actions ejecuta los funcionales en cada push.

## Instalarlo como skill de Claude

Comprime la carpeta con el nombre de la skill (`extraer-sprites-spectrum/` con `SKILL.md`, `scripts/` y `tests/` dentro) en un `.zip` o `.skill` y súbela como skill.

## Limitaciones

- Solo 48K (no se emula la paginación de 128K).
- Los bloques TZX 0x19 (generalizados) se listan, pero no se decodifican. La carga simulada de SkoolKit cubre la mayoría de turbos y protecciones (Speedlock 2 incluido); si falla, parte de un snapshot hecho con un emulador.
- Formatos todavía no automatizados: filas en zigzag y sprites pre-desplazados localizados mediante una tabla de punteros (como los de Green Beret).

## Autoría

Joaquín ([@JoaquinSiabra](https://github.com/JoaquinSiabra)), con Claude (Anthropic) como coautor.

## Aviso

Los juegos y sus gráficos tienen copyright de sus autores. Este repositorio no incluye cintas ni gráficos extraídos; `.gitignore` excluye cintas, snapshots y carpetas de salida.
