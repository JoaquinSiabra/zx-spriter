"""view.py and export.py end to end on a synthetic 64 KB memory image."""
import json, random, unittest
from helpers import *
from PIL import Image
import zxcommon as zc


class TestViewExport(TmpCase):
    def setUp(self):
        super().setUp()
        rng = random.Random(5)
        mem = bytearray(65536)
        # 4 sprites 16x16 column-major at 0x6000
        self.cols = [{(x, y) for x in range(16) for y in range(16) if rng.random() < 0.3} for _ in range(4)]
        for i, pts in enumerate(self.cols):
            for c in range(2):
                for y in range(16):
                    v = sum(0x80 >> b for b in range(8) if (c * 8 + b, y) in pts)
                    mem[0x6000 + i * 32 + c * 16 + y] = v
        # 10 tiles 8x8 at 0x7000
        mem[0x7000:0x7050] = bytes(rng.randrange(256) for _ in range(80))
        # masked block: 2 frames 16x24 at 0x8000, stored bottom-up
        self.blk = [random_shape(16, 24, rng) for _ in range(2)]
        flipped = [{(x, 23 - y) for x, y in f} for f in self.blk]
        g = b''.join(rows_bytes(f, 2, 24) for f in flipped)
        m = b''.join(rows_bytes(mask_for(f, 16, 24), 2, 24, invert=True) for f in flipped)
        mem[0x8000:0x8000 + 192] = g + m
        (self.tmp / 'mem.bin').write_bytes(mem)
        (self.tmp / 'b.json').write_text(json.dumps([{'addr': 0x8000, 'w': 2, 'h': 24, 'n': 2},
                                                     {'gap': [0x80C0, 0x80FF]}]))
        scr = bytes(6144) + bytes([7] * 768)
        (self.tmp / 'c.tzx').write_bytes(tzx(std_block(header(3, 'S', 6912, 16384)), turbo_block(data(scr))))

    def test_view_modes(self):
        run('view.py', 'grid', 'mem.bin', '0x6000', '4', 'g.png', '--fmt', 'cols', '--w', '2', '--h', '16', cwd=self.tmp)
        run('view.py', 'strips', 'mem.bin', '0x6000', '0x6400', 's.png', '--w', '2', cwd=self.tmp)
        run('view.py', 'blocks', 'mem.bin', 'b.json', '-', 'b.png', '--flip', cwd=self.tmp)
        for f in ('g.png', 's.png', 'b.png'):
            im = Image.open(self.tmp / f)
            self.assertGreater(im.width, 50); self.assertGreater(im.height, 30)

    def test_export(self):
        spec = {'title': 'Sintetico', 'memory': 'mem.bin', 'tape': 'c.tzx', 'sets': [
            {'name': 'spr', 'addr': 0x6000, 'count': 4, 'fmt': 'cols', 'w': 2, 'h': 16, 'note': 'n'},
            {'name': 'til', 'addr': 0x7000, 'count': 10, 'fmt': 'rows', 'w': 1, 'h': 8, 'first': 32},
            {'name': 'blk', 'blocks': 'b.json', 'flip': True}]}
        (self.tmp / 'spec.json').write_text(json.dumps(spec))
        out = run('export.py', 'spec.json', 'o', cwd=self.tmp).stdout
        self.assertIn('spr=4', out); self.assertIn('til=10', out); self.assertIn('blk=2', out)
        o = self.tmp / 'o'
        for i, pts in enumerate(self.cols):
            self.assertEqual(image_pixels(Image.open(o / 'spr' / ('spr_%03d.png' % i)))[0], pts)
        self.assertTrue((o / 'til' / 'til_032.png').exists() and (o / 'til' / 'til_041.png').exists())
        for i, f in enumerate(self.blk):
            ink, opaque = image_pixels(Image.open(o / 'blk' / ('blk_%03d_16x24.png' % i)))
            self.assertEqual(ink, f)
            self.assertEqual(opaque, mask_for(f, 16, 24) - f)
        for f in ('hoja_spr.png', 'hoja_til.png', 'hoja_blk.png', 'pantalla_carga_1.png', 'pantalla_carga_1_x3.png'):
            self.assertTrue((o / f).exists(), f)
        idx = json.loads((o / 'indice.json').read_text())
        self.assertEqual(idx['screens'], 1)
        sets = {s['name']: s for s in idx['sets']}
        self.assertEqual((sets['spr']['addr'], sets['spr']['end'], sets['spr']['stride']), (0x6000, 0x607F, 32))
        self.assertEqual([f['addr'] for f in sets['blk']['frames']], [0x8000, 0x8030])


if __name__ == '__main__':
    unittest.main()
