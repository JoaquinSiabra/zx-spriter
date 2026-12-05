"""drive.py + sources.py end to end with a tiny synthetic Z80 program (no copyrighted data).

The program (at 0x8000) loops forever:
    copy 8 bytes of static graphic 0x9000 -> buffer 0xA000 (LDIR)
    copy the buffer to the screen at 0x4000, one byte per pixel row
    read keyboard row DFFE; if P is pressed write 1 to 0xB000
"""
import unittest
from helpers import *
from PIL import Image
from skoolkit.snapshot import write_snapshot

PROG = bytes([
    0x31, 0x00, 0xFF,        # 8000 LD SP,0xFF00
    0x21, 0x00, 0x90,        # 8003 LD HL,0x9000      <- loop
    0x11, 0x00, 0xA0,        # 8006 LD DE,0xA000
    0x01, 0x08, 0x00,        # 8009 LD BC,8
    0xED, 0xB0,              # 800C LDIR
    0x21, 0x00, 0xA0,        # 800E LD HL,0xA000
    0x11, 0x00, 0x40,        # 8011 LD DE,0x4000
    0x06, 0x08,              # 8014 LD B,8
    0x7E,                    # 8016 LD A,(HL)          <- l2
    0x12,                    # 8017 LD (DE),A
    0x23,                    # 8018 INC HL
    0x14,                    # 8019 INC D
    0x10, 0xFA,              # 801A DJNZ l2
    0x3E, 0xDF,              # 801C LD A,0xDF
    0xDB, 0xFE,              # 801E IN A,(0xFE)
    0xCB, 0x47,              # 8020 BIT 0,A
    0x20, 0xDF,              # 8022 JR NZ,loop
    0x3E, 0x01,              # 8024 LD A,1
    0x32, 0x00, 0xB0,        # 8026 LD (0xB000),A
    0x18, 0xD8,              # 8029 JR loop
])
SPRITE = bytes([0x3C, 0x42, 0x81, 0xA5, 0x81, 0x99, 0x42, 0x3C])


class TestDriveE2E(TmpCase):
    def setUp(self):
        super().setUp()
        ram = [0] * 49152
        for i, b in enumerate(PROG):
            ram[0x8000 - 0x4000 + i] = b
        for i, b in enumerate(SPRITE):
            ram[0x9000 - 0x4000 + i] = b
        for i in range(768):
            ram[0x1800 + i] = 0x38               # paper white, ink black
        write_snapshot(str(self.tmp / 'prog.z80'), ram, ['pc=32768', 'sp=65280'], ['iff=0'])

    def test_drive_probe_and_sources(self):
        script = ('wait:2,shot:a,dump:m1,poke:0xB001:0x55,key:P:2,dump:m2,'
                  'save:s,release,probe:2:p')
        out = run('drive.py', 'prog.z80', 'r', script, cwd=self.tmp).stdout
        self.assertIn('probe:', out)
        r = self.tmp / 'r'
        m1, m2 = (r / 'm1.bin').read_bytes(), (r / 'm2.bin').read_bytes()
        self.assertEqual(len(m1), 65536)
        self.assertEqual(m1[0xB000], 0)                       # P not pressed yet
        self.assertEqual(m2[0xB000], 1)                       # key step reached the program
        self.assertEqual(m2[0xB001], 0x55)                    # poke step
        self.assertEqual(bytes(m1[0x4000 + i * 256] for i in range(8)), SPRITE)
        im = Image.open(r / 'a.png')
        self.assertEqual(im.size, (512, 384))
        self.assertEqual(im.getpixel((5, 0)), (0, 0, 0))      # ink of 0x3C row 0, pixel 2 (x2)
        self.assertEqual(im.getpixel((0, 0)), (205, 205, 205))
        # resume from the saved snapshot
        run('drive.py', str(r / 's.z80'), 'r2', 'wait:1,dump:m3', cwd=self.tmp)
        self.assertEqual((self.tmp / 'r2' / 'm3.bin').read_bytes()[0xB000], 1)
        # the probe traces screen <- buffer <- static graphic
        out = run('sources.py', str(r / 'p.pkl'), cwd=self.tmp).stdout
        self.assertIn('BUFFER 40960-40967', out)
        self.assertIn('STATIC 36864-36871', out)
        self.assertIn('36864-36871', out.split('STATIC source regions')[1])

    def test_unknown_step(self):
        p = run('drive.py', 'prog.z80', 'r', 'volar:3', cwd=self.tmp, check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('unknown step', p.stdout + p.stderr)


if __name__ == '__main__':
    unittest.main()
