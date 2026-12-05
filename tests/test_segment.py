"""segment.py on synthetic masked banks with known block boundaries."""
import json, random, unittest
from helpers import *


def block(rng, w, h, n, pad_top=0, pad_bottom=0):
    frames = [random_shape(w * 8, h, rng, pad_top, pad_bottom) for _ in range(n)]
    g = b''.join(rows_bytes(f, w, h) for f in frames)
    m = b''.join(rows_bytes(mask_for(f, w * 8, h), w, h, invert=True) for f in frames)
    return g + m


def noise(rng, n):
    # dense random bytes: graphic AND mask is almost never zero
    return bytes(rng.randrange(256) | 0x81 for _ in range(n))


class TestSegment(TmpCase):
    def seg(self, mem, start, end, *opts):
        (self.tmp / 'm.bin').write_bytes(mem)
        out = run('segment.py', 'm.bin', hex(start), hex(end), *opts, '-o', 'b.json', cwd=self.tmp).stdout
        return json.loads((self.tmp / 'b.json').read_text()), out

    def test_variable_heights_and_frames(self):
        rng = random.Random(7)
        layout = [(16, 1), (16, 1), (16, 2), (24, 2), (16, 4), (24, 1)]
        mem = bytearray(65536)
        p = start = 0xE000
        expected = []
        for h, n in layout:
            b = block(rng, 2, h, n)
            mem[p:p + len(b)] = b
            expected.append({'addr': p, 'w': 2, 'h': h, 'n': n})
            p += len(b)
        mem[p:p + 64] = noise(rng, 64)
        got, out = self.seg(mem, start, p + 64, '--w', '2', '--heights', '24/16')
        self.assertEqual(got, expected)
        self.assertIn('stop at 0x%04X' % p, out)

    def test_resync_over_unmasked_gap_with_row_alignment(self):
        """Gap of 3 unmasked 24x24 frames ending in zero bytes, followed by blocks whose
        first rows are blank: offsets of 1-2 bytes also pass the AND test, the resync must
        still land on the row-aligned start (regression of the Jack the Nipper 0xEFE7 bug)."""
        rng = random.Random(11)
        mem = bytearray(65536)
        start = p = 0xC000
        expected = []
        b = block(rng, 3, 24, 2)
        mem[p:p + len(b)] = b; expected.append({'addr': p, 'w': 3, 'h': 24, 'n': 2}); p += len(b)
        gap = bytearray(noise(rng, 216)); gap[-3:] = b'\x00\x00\x00'
        mem[p:p + 216] = gap; gap_start = p; p += 216
        for _ in range(3):
            b = block(rng, 3, 32, 2, pad_top=2, pad_bottom=2)
            mem[p:p + len(b)] = b; expected.append({'addr': p, 'w': 3, 'h': 32, 'n': 2}); p += len(b)
        got, _ = self.seg(mem, start, p, '--w', '3', '--heights', '24/32', '--frames', '4/2/1', '--resync', '256')
        blocks = [x for x in got if 'addr' in x]
        gaps = [x['gap'] for x in got if 'gap' in x]
        self.assertEqual(blocks, expected)
        self.assertEqual(gaps, [[gap_start, gap_start + 215]])

    def test_mask_first(self):
        rng = random.Random(3)
        mem = bytearray(65536)
        f = random_shape(16, 16, rng)
        g, m = rows_bytes(f, 2, 16), rows_bytes(mask_for(f, 16, 16), 2, 16, invert=True)
        mem[0xD000:0xD040] = m + g
        got, _ = self.seg(mem, 0xD000, 0xD040, '--w', '2', '--heights', '16', '--mask-first')
        self.assertEqual(got, [{'addr': 0xD000, 'w': 2, 'h': 16, 'n': 1}])
        # documented limitation: the AND test is symmetric, the wrong order also passes
        got, out = self.seg(mem, 0xD000, 0xD040, '--w', '2', '--heights', '16')
        self.assertEqual(got, [{'addr': 0xD000, 'w': 2, 'h': 16, 'n': 1}])


if __name__ == '__main__':
    unittest.main()
