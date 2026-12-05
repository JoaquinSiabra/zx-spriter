"""zxcommon: graphic decoders checked against independent encoders, keyboard/Kempston input."""
import random, unittest
from helpers import *
import zxcommon as zc


def pixel_of(pts):
    return lambda x, y: (x, y) in pts


def enc(pts, fmt, w, h, flip=False):
    """Independent encoder: the inverse of each documented format."""
    def byte(col, y):
        yy = h - 1 - y if flip else y        # stored row y holds image row yy
        v = 0
        for b in range(8):
            if (col * 8 + b, yy) in pts:
                v |= 0x80 >> b
        return v
    out = bytearray(w * h)
    for y in range(h):
        for col in range(w):
            if fmt == 'rows':
                i = y * w + col
            elif fmt == 'cols':
                i = col * h + y
            elif fmt == 'cells':
                i = ((y // 8) * w + col) * 8 + y % 8
            elif fmt == 'cellcols':
                i = (col * (h // 8) + y // 8) * 8 + y % 8
            out[i] = byte(col, y)
    return bytes(out)


def ink_of(im):
    return image_pixels(im)[0]


class TestDecode(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(1234)

    def check(self, fmt, w, h, flip=False):
        pts = {(x, y) for x in range(w * 8) for y in range(h) if self.rng.random() < 0.4}
        mem = bytearray(65536)
        a = 30000
        mem[a:a + w * h] = enc(pts, fmt, w, h, flip)
        im = zc.decode(mem, a, fmt, w, h, None, flip)
        self.assertEqual(im.size, (w * 8, h))
        self.assertEqual(ink_of(im), pts, '%s w=%d h=%d flip=%s' % (fmt, w, h, flip))

    def test_formats(self):
        for fmt in ('rows', 'cols', 'cells', 'cellcols'):
            for w, h in ((1, 8), (2, 16), (3, 24), (3, 32)):
                for flip in (False, True):
                    self.check(fmt, w, h, flip)

    def test_interleaved_and_block_masks(self):
        w, h = 2, 16
        g = random_shape(16, 16, self.rng)
        opaque = mask_for(g, 16, 16)
        gb, mb = rows_bytes(g, w, h), rows_bytes(opaque, w, h, invert=True)
        layouts = {
            'ib': bytes(x for pair in zip(mb, gb) for x in pair),
            'ia': bytes(x for pair in zip(gb, mb) for x in pair),
            'bb': mb + gb,
            'ba': gb + mb,
        }
        for mode, blob in layouts.items():
            mem = bytearray(65536); mem[40000:40000 + len(blob)] = blob
            self.assertEqual(zc.item_size('rows', w, h, mode), 64)
            im = zc.decode(mem, 40000, 'rows', w, h, mode, show_mask=True)
            ink, grey = image_pixels(im)
            self.assertEqual(ink, g, mode)
            self.assertEqual(grey, opaque - g, mode)

    def test_decode_masked_and_blocks(self):
        rng = self.rng
        frames = [random_shape(16, 24, rng) for _ in range(3)]
        g = b''.join(rows_bytes(f, 2, 24) for f in frames)
        m = b''.join(rows_bytes(mask_for(f, 16, 24), 2, 24, invert=True) for f in frames)
        mem = bytearray(65536)
        mem[50000:50000 + len(g) + len(m)] = g + m
        un = bytes(rng.randrange(256) for _ in range(48))
        mem[50500:50548] = un
        bl = [{'addr': 50000, 'w': 2, 'h': 24, 'n': 3}, {'addr': 50500, 'w': 2, 'h': 24, 'n': 0}]
        out = list(zc.block_frames(mem, bl))
        self.assertEqual([o[0] for o in out], [50000, 50048, 50096, 50500])
        for f, (_, _, _, n, im) in zip(frames, out):
            ink, opaque = image_pixels(im)
            self.assertEqual(ink, f)
            self.assertEqual(opaque, mask_for(f, 16, 24) - f)
            self.assertEqual(im.getpixel((0, 0))[3], 0)            # transparent corner
        ink, opaque = image_pixels(out[3][4])
        self.assertEqual(len(ink) + len(opaque), 16 * 24)          # unmasked: fully opaque
        # mask_first swaps graphic and mask blocks
        mem2 = bytearray(65536); mem2[50000:50000 + len(g) + len(m)] = m + g
        out2 = list(zc.block_frames(mem2, bl[:1], mask_first=True))
        self.assertEqual(image_pixels(out2[1][4])[0], frames[1])


class TestInput(unittest.TestCase):
    def test_keyboard_rows(self):
        t = zc.Tracer()
        self.assertEqual(t.read_port(None, 0xDFFE), 0xBF)   # 5 keys up, EAR bit (6) low
        t.press('P')
        self.assertEqual(t.read_port(None, 0xDFFE) & 0x1F, 0x1E)  # P = bit 0 of row DFFE
        self.assertEqual(t.read_port(None, 0xFBFE) & 0x1F, 0x1F)  # other rows untouched
        self.assertEqual(t.read_port(None, 0x00FE) & 0x1F, 0x1E)  # all rows selected
        t.press('ENTER'); t.release('P')
        self.assertEqual(t.read_port(None, 0xBFFE) & 0x1F, 0x1E)
        t.release()
        self.assertEqual(t.read_port(None, 0x00FE) & 0x1F, 0x1F)

    def test_kempston(self):
        self.assertEqual(zc.Tracer().read_port(None, 31), 0xFF)    # not connected
        t = zc.Tracer(kempston=True)
        self.assertEqual(t.read_port(None, 31), 0)
        t.press('J_FIRE'); t.press('J_LEFT')
        self.assertEqual(t.read_port(None, 31), 16 | 2)


if __name__ == '__main__':
    unittest.main()
