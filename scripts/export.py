"""Export graphic sets described in a JSON spec.

  python3 -I export.py SPEC.json OUTDIR

SPEC.json:
{
  "title": "Juego (editor, año)",
  "memory": "ruta/mem.bin",                  # 64 KB image (drive.py dump)
  "tape": "ruta/juego.tzx",                  # optional: SCREEN$ blocks -> pantallas
  "sets": [
    {"name": "sprites", "addr": 24576, "count": 288, "fmt": "cols", "w": 2, "h": 16,
     "per_row": 16, "scale": 3, "first": 0, "mask": null, "flip": false, "stride": null,
     "labels": null, "note": "texto libre para el índice"},
    {"name": "personajes", "blocks": "blocks.json", "fmt": "rows", "flip": true, "mask_first": false,
     "per_row": 12, "scale": 3, "note": "bloques con máscara de segment.py (n=0: frame sin máscara)"}
  ]
}
Blocks sets export RGBA PNGs: white ink, black opaque (mask), transparent background.
Writes OUTDIR/<name>/<name>_NNN.png (white ink on transparent, original size),
OUTDIR/hoja_<name>.png (labelled sheet), OUTDIR/indice.json and screen PNGs.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zxcommon import decode, item_size, scr_image, block_frames
from view import sheet
import zxtape


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    spec = json.load(open(spec_path))
    base = os.path.dirname(os.path.abspath(spec_path))
    mem = open(os.path.join(base, spec['memory']), 'rb').read()
    os.makedirs(out, exist_ok=True)
    index = {'title': spec.get('title'), 'sets': []}
    for s in spec['sets']:
        if 'blocks' in s:
            bl = s['blocks']
            if isinstance(bl, str):
                bl = json.load(open(os.path.join(base, bl)))
            bl = [b for b in bl if 'addr' in b]
            fr = list(block_frames(mem, bl, s.get('fmt', 'rows'), s.get('flip', False), s.get('mask_first', False)))
            d = os.path.join(out, s['name'])
            os.makedirs(d, exist_ok=True)
            labels, frames = [], []
            for i, (addr, w, h, n, im) in enumerate(fr):
                lab = '%03d_%dx%d' % (i, w * 8, h)
                im.save(os.path.join(d, '%s_%s.png' % (s['name'], lab)))
                labels.append(str(i))
                frames.append({'n': i, 'addr': addr, 'hex': '0x%04X' % addr, 'size': '%dx%d' % (w * 8, h),
                               'frames_in_block': n, 'masked': n > 0})
            sheet([f[4] for f in fr], labels, s.get('per_row', 12), s.get('scale', 3),
                  '%s: %d frames (gris = transparente, negro = opaco)' % (s['name'], len(fr)),
                  bg_cell=(90, 90, 110)).save(os.path.join(out, 'hoja_%s.png' % s['name']))
            index['sets'].append({'name': s['name'], 'type': 'blocks', 'note': s.get('note'), 'frames': frames})
            continue
        fmt, w, h = s.get('fmt', 'rows'), s.get('w', 2), s.get('h', 16)
        mask, flip = s.get('mask'), s.get('flip', False)
        stride = s.get('stride') or item_size(fmt, w, h, mask)
        first = s.get('first', 0)
        labels = s.get('labels') or ['%03d' % (first + i) for i in range(s['count'])]
        ims = [decode(mem, s['addr'] + i * stride, fmt, w, h, mask, flip) for i in range(s['count'])]
        d = os.path.join(out, s['name'])
        os.makedirs(d, exist_ok=True)
        for im, lab in zip(ims, labels):
            im.save(os.path.join(d, '%s_%s.png' % (s['name'], lab)))
        title = '%s @0x%04X: %d x %dx%d (%s)' % (s['name'], s['addr'], s['count'], w * 8, h, fmt)
        sheet(ims, labels, s.get('per_row', 16), s.get('scale', 3), title).save(
            os.path.join(out, 'hoja_%s.png' % s['name']))
        index['sets'].append({k: s.get(k) for k in ('name', 'count', 'fmt', 'mask', 'flip', 'note')} |
                             {'addr': s['addr'], 'end': s['addr'] + stride * s['count'] - 1,
                              'size': '%dx%d' % (w * 8, h), 'stride': stride})
    if spec.get('tape'):
        d = open(os.path.join(base, spec['tape']), 'rb').read()
        blocks = zxtape.parse_tzx(d) if d[:8] == b'ZXTape!\x1a' else zxtape.parse_tap(d)
        n = 0
        for i, (kind, data) in enumerate(blocks):
            if data is not None and len(data) == 6914:
                n += 1
                scr_image(data[1:-1]).save(os.path.join(out, 'pantalla_carga_%d.png' % n))
                scr_image(data[1:-1], 3).save(os.path.join(out, 'pantalla_carga_%d_x3.png' % n))
        index['screens'] = n
    json.dump(index, open(os.path.join(out, 'indice.json'), 'w'), indent=2, ensure_ascii=False)
    print('ok:', ', '.join('%s=%d' % (s['name'], s.get('count', len(s.get('frames', [])))) for s in index['sets']))


if __name__ == '__main__':
    main()
