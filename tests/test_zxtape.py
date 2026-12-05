"""zxtape.py: block parsing (TZX and TAP), header description, dumps and SCREEN$ rendering."""
import unittest
from helpers import *


class TestZxTape(TmpCase):
    def make_screen(self):
        bitmap = bytearray(6144)
        bitmap[0] = 0xF0                         # (0..3, 0) ink, (4..7, 0) paper
        attrs = bytearray([2 | (6 << 3)] * 768)  # ink red, paper yellow, no bright
        return bytes(bitmap + attrs)

    def test_tzx_listing_dump_and_screens(self):
        scr = self.make_screen()
        t = tzx(archive_block([(0, 'Juego'), (2, 'Autor')]),
                std_block(header(0, 'CARGADOR', 10, 10)),
                std_block(data(b'\x00' * 10)),
                std_block(header(3, 'PRUEBA', 6912, 16384)),
                group_start('Turbo'), tone_block(), pulses_block(),
                turbo_block(data(scr)), group_end(), text_block('fin'))
        (self.tmp / 'c.tzx').write_bytes(t)
        out = run('zxtape.py', 'c.tzx', '--dump', 'd', '--screens', 's', cwd=self.tmp).stdout
        self.assertIn('archive-info: Juego | Autor', out)
        self.assertIn("HEADER Program 'CARGADOR  ' len=10 autostart=10", out)
        self.assertIn("HEADER Bytes 'PRUEBA    ' len=6912 start=16384", out)
        self.assertIn('SCREEN$ size', out)
        self.assertIn('group: Turbo', out)
        self.assertIn('text: fin', out)
        dumps = sorted(p.name for p in (self.tmp / 'd').iterdir())
        self.assertEqual(len(dumps), 4)
        self.assertTrue(any('turbo' in n for n in dumps))
        from PIL import Image
        im = Image.open(self.tmp / 's' / 'pantalla_blk07.png')
        self.assertEqual(im.size, (256, 192))
        self.assertEqual(im.getpixel((0, 0)), (205, 0, 0))      # ink red
        self.assertEqual(im.getpixel((5, 0)), (205, 205, 0))    # paper yellow
        self.assertEqual(Image.open(self.tmp / 's' / 'pantalla_blk07_x3.png').size, (768, 576))

    def test_tap(self):
        (self.tmp / 'c.tap').write_bytes(tap(header(3, 'CODIGO', 4, 32768), data(b'\x01\x02\x03\x04')))
        out = run('zxtape.py', 'c.tap', cwd=self.tmp).stdout.splitlines()
        self.assertEqual(len(out), 2)
        self.assertIn("HEADER Bytes 'CODIGO    ' len=4 start=32768", out[0])
        self.assertIn('DATA flag=FF payload=4', out[1])

    def test_unknown_block_fails_cleanly(self):
        (self.tmp / 'c.tzx').write_bytes(tzx(b'\x99\x00\x00'))
        p = run('zxtape.py', 'c.tzx', cwd=self.tmp, check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('unknown TZX block 0x99', p.stdout + p.stderr)


if __name__ == '__main__':
    unittest.main()
