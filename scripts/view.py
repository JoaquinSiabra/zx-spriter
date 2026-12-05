"""Render memory to look for / confirm graphics.

Grid of items in a given format (see zxcommon.decode):
  python3 -I view.py grid MEM.bin START COUNT OUT.png --fmt cols --w 2 --h 16
        [--mask ib|ia|bb|ba] [--flip] [--stride N] [--per-row 16] [--scale 3] [--first 0]

Masked animation blocks found by segment.py (grey = transparent, black = opaque):
  python3 -I view.py blocks MEM.bin BLOCKS.json - OUT.png [--flip] [--mask-first] [--fmt rows]

Raw strips (exploration when the format is unknown; columns of W bytes):
  python3 -I view.py strips MEM.bin START END OUT.png --w 2 [--rows 256]

MEM.bin is a 64 KB image (drive.py dump:NAME). Addresses are decimal or 0x...
"""
import argparse, os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
from zxcommon import decode, item_size, block_frames


def sheet(images, labels, per_row, scale, title=None, gap=4, bg_cell=(0, 0, 0)):
    w = max(i.width for i in images) * scale
    h = max(i.height for i in images) * scale
    lab, top = 12, (22 if title else 0)
    rows = (len(images) + per_row - 1) // per_row
    cw, ch = w + gap * 2, h + lab + gap
    img = Image.new('RGB', (per_row * cw + gap, top + rows * ch + gap), (24, 24, 32))
    dr = ImageDraw.Draw(img)
    if title:
        dr.text((gap, 5), title, fill=(255, 255, 255))
    for i, im in enumerate(images):
        r, c = divmod(i, per_row)
        x, y = gap + c * cw, top + r * ch
        dr.text((x, y), labels[i], fill=(230, 200, 60))
        bg = Image.new('RGB', (w, h), bg_cell)
        big = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        bg.paste(big, (0, 0), big)
        img.paste(bg, (x, y + lab))
    return img


def strips(mem, start, end, w, rows, scale=2):
    total = (end - start + w - 1) // w
    cols = (total + rows - 1) // rows
    cw = w * 8 + 4
    img = Image.new('RGB', (cols * cw, rows + 12), (60, 0, 0))
    px = img.load()
    for r in range(total):
        c, y = divmod(r, rows)
        for b in range(w):
            a = start + r * w + b
            if a >= end:
                break
            v = mem[a]
            for bit in range(8):
                px[c * cw + b * 8 + bit, y + 12] = (255, 255, 255) if v & (0x80 >> bit) else (0, 0, 0)
    dr = ImageDraw.Draw(img)
    for c in range(0, cols, 2):
        dr.text((c * cw, 0), str(start + c * rows * w), fill=(255, 255, 0))
    return img.resize((img.width * scale, img.height * scale), Image.NEAREST)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['grid', 'strips', 'blocks'])
    ap.add_argument('mem'); ap.add_argument('start'); ap.add_argument('n'); ap.add_argument('out')
    ap.add_argument('--fmt', default='rows'); ap.add_argument('--w', type=int, default=2)
    ap.add_argument('--h', type=int, default=16); ap.add_argument('--mask')
    ap.add_argument('--flip', action='store_true'); ap.add_argument('--stride', type=int)
    ap.add_argument('--per-row', type=int, default=16); ap.add_argument('--scale', type=int, default=3)
    ap.add_argument('--first', type=int, default=0); ap.add_argument('--rows', type=int, default=256)
    ap.add_argument('--mask-first', action='store_true')
    a = ap.parse_args()
    mem = open(a.mem, 'rb').read()
    if a.mode == 'blocks':
        bl = [b for b in json.load(open(a.start)) if 'addr' in b]
        fr = list(block_frames(mem, bl, a.fmt, a.flip, a.mask_first))
        labs = ['%d %s' % (i, '%04X' % f[0]) for i, f in enumerate(fr)]
        sheet([f[4] for f in fr], labs, a.per_row, a.scale, title='%s: %d frames' % (a.start, len(fr)),
              bg_cell=(90, 90, 110)).save(a.out)
        return
    start = int(a.start, 0)
    if a.mode == 'strips':
        strips(mem, start, int(a.n, 0), a.w, a.rows).save(a.out)
        return
    stride = a.stride or item_size(a.fmt, a.w, a.h, a.mask)
    ims, labs = [], []
    for i in range(int(a.n, 0)):
        addr = start + i * stride
        if addr + stride > 65536:
            break
        ims.append(decode(mem, addr, a.fmt, a.w, a.h, a.mask, a.flip, show_mask=bool(a.mask)))
        labs.append(str(a.first + i))
    sheet(ims, labs, a.per_row, a.scale,
          title='%s @%d (0x%04X) fmt=%s %dx%d stride=%d' % (os.path.basename(a.mem), start, start, a.fmt,
                                                           a.w * 8, a.h, stride)).save(a.out)


if __name__ == '__main__':
    main()
