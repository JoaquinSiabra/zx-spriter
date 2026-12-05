# Tests

```bash
pip install skoolkit pillow
cd tests
python3 -m unittest -v                         # funcionales (+ regresión si hay cintas)
ZX_TAPES=/ruta/cintas python3 -m unittest -v   # con regresión sobre juegos reales
```

## Funcionales (sin cintas, datos sintéticos)

| Fichero | Qué comprueba |
|---|---|
| `test_zxtape.py` | TZX (bloques 0x10, 0x11, 0x12, 0x13, 0x21, 0x22, 0x30, 0x32) y TAP; descripción de cabeceras, volcados, render de SCREEN$, error ante bloques desconocidos |
| `test_decoders.py` | formatos `rows/cols/cells/cellcols`, `flip`, máscaras `ib/ia/bb/ba` y bloques con máscara, comparados con codificadores independientes; teclado y Kempston |
| `test_segment.py` | bancos sintéticos con altos y número de frames variables; resincronización tras un hueco de frames sin máscara con relleno (caso real de Jack the Nipper); `--mask-first` y la simetría de la prueba |
| `test_sources.py` | cadena pantalla ← buffer ← datos estáticos, filtro de pila y `--stack`, `--pc` |
| `test_view_export.py` | `view.py` (grid, strips, blocks) y `export.py` (sets normales, bloques y pantallas de la cinta) con comparación de píxeles |
| `test_drive_e2e.py` | un programa Z80 de 43 bytes ejecutado con `drive.py`: teclas, `poke`, capturas, volcados, `save` y reanudación, `probe` + `sources.py` |

## Regresión (juegos reales)

`test_regression_games.py` ejecuta el proceso completo con Monty on the Run, Jack the Nipper y Green Beret (cargar → llegar a la partida → segmentar → exportar → sondear) y compara con `golden.json`:
- el sondeo sigue encontrando las zonas gráficas conocidas;
- `segment.py` da los mismos bloques;
- los píxeles exportados son idénticos (hash por conjunto);
- la memoria tras `drive.py` es idéntica (solo si la versión de SkoolKit coincide).

Las cintas **no** están en el repositorio (copyright). Ponlas en `tests/cintas/` (está en `.gitignore`) o indica su carpeta con `ZX_TAPES`; tienen que llamarse `MontyOnTheRun.tzx.zip`, `JackTheNipper.tzx.zip` y `GreenBeret.tzx.zip`. Si faltan, esos tests se saltan.

Después de un cambio **intencionado** en la salida, revisa las hojas y regenera las referencias:
```bash
ZX_TAPES=/ruta/cintas python3 tests/make_golden.py [monty jack greenberet]
```

Comprobado al crearlos: cuatro fallos introducidos a propósito (índice de `cols`, desempate de `segment.py`, mapa del teclado y seguimiento de buffers en `sources.py`) hacen fallar al menos un test cada uno.
