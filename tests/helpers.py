"""Shared helpers for the tests: paths, script runner and synthetic data builders."""
import hashlib, os, random, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))


def run(script, *args, cwd=None, check=True):
    """Run a skill script; returns CompletedProcess (text). No -I here: it would hide
    packages installed with pip --user. Running a file already keeps the current
    directory off sys.path (only the trusted scripts/ folder is added)."""
    p = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                       cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise AssertionError('%s failed (%d)\nSTDOUT:\n%s\nSTDERR:\n%s' % (script, p.returncode, p.stdout, p.stderr))
    return p


class TmpCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def png_pixels_sha(folder):
    """Hash of every PNG's pixels in a folder (sorted by name). Independent of PNG encoding."""
    from PIL import Image
    h = hashlib.sha256()
    files = sorted(f for f in os.listdir(folder) if f.endswith('.png'))
    for f in files:
        im = Image.open(os.path.join(folder, f)).convert('RGBA')
        h.update(f.encode()); h.update(struct.pack('<II', *im.size)); h.update(im.tobytes())
    return h.hexdigest(), len(files)


# ------------------------------------------------------------------ tapes
def tzx(*blocks):
    return b'ZXTape!\x1a\x01\x14' + b''.join(blocks)


def xor(data):
    c = 0
    for b in data:
        c ^= b
    return c


def header(kind, name, length, p1, p2=32768):
    d = bytes([0, kind]) + name.encode().ljust(10)[:10] + struct.pack('<HHH', length, p1, p2)
    return d + bytes([xor(d)])


def data(payload, flag=0xFF):
    d = bytes([flag]) + payload
    return d + bytes([xor(d)])


def std_block(d, pause=1000):
    return b'\x10' + struct.pack('<HH', pause, len(d)) + d


def turbo_block(d):
    timing = struct.pack('<HHHHHHBH', 2168, 667, 735, 855, 1710, 3223, 8, 1000)
    return b'\x11' + timing + struct.pack('<I', len(d))[:3] + d


def tone_block():
    return b'\x12' + struct.pack('<HH', 2168, 100)


def pulses_block():
    return b'\x13' + bytes([2]) + struct.pack('<HH', 667, 735)


def group_start(name):
    return b'\x21' + bytes([len(name)]) + name.encode()


def group_end():
    return b'\x22'


def text_block(t):
    return b'\x30' + bytes([len(t)]) + t.encode()


def archive_block(fields):
    body = bytes([len(fields)]) + b''.join(bytes([i, len(f)]) + f.encode() for i, f in fields)
    return b'\x32' + struct.pack('<H', len(body)) + body


def tap(*blocks):
    return b''.join(struct.pack('<H', len(b)) + b for b in blocks)


# ------------------------------------------------------------------ sprites
def random_shape(w_px, h, rng, pad_top=0, pad_bottom=0):
    """Random blob (set of (x,y)) with a 1px empty margin on the sides."""
    pts = set()
    cx, cy = w_px // 2, h // 2
    for y in range(pad_top, h - pad_bottom):
        half = rng.randint(1, max(1, w_px // 2 - 2))
        for x in range(cx - half, cx + half):
            if rng.random() < 0.6:
                pts.add((x, y))
    if not pts:
        pts.add((cx, cy))
    return pts


def mask_for(pts, w_px, h):
    """Opaque (bit 0) on the dilated shape, transparent (bit 1) elsewhere."""
    opaque = set()
    for x, y in pts:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if 0 <= x + dx < w_px and 0 <= y + dy < h:
                    opaque.add((x + dx, y + dy))
    return opaque


def rows_bytes(pts, w, h, invert=False):
    """Encode a pixel set as row-major bytes (w bytes per row)."""
    out = bytearray(w * h)
    for y in range(h):
        for c in range(w):
            v = 0
            for b in range(8):
                on = (c * 8 + b, y) in pts
                if on != invert:
                    v |= 0x80 >> b
            out[y * w + c] = v
    return bytes(out)


def image_pixels(im):
    """Set of (x,y) of white ink pixels and set of opaque black pixels in an RGBA image."""
    ink, opaque = set(), set()
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and (r, g, b) == (255, 255, 255):
                ink.add((x, y))
            elif a:
                opaque.add((x, y))
    return ink, opaque
