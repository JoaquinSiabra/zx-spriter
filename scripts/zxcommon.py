"""Common helpers: ZX palette, screen rendering, keyboard map, graphic decoders."""
from PIL import Image

PAL = [(0, 0, 0), (0, 0, 205), (205, 0, 0), (205, 0, 205), (0, 205, 0), (0, 205, 205), (205, 205, 0), (205, 205, 205),
       (0, 0, 0), (0, 0, 255), (255, 0, 0), (255, 0, 255), (0, 255, 0), (0, 255, 255), (255, 255, 0), (255, 255, 255)]

# Keyboard: half-row index (bit of high byte of port that is 0) -> keys bit0..bit4
ROWS = [
    ['CAPS', 'Z', 'X', 'C', 'V'],          # FEFE
    ['A', 'S', 'D', 'F', 'G'],             # FDFE
    ['Q', 'W', 'E', 'R', 'T'],             # FBFE
    ['1', '2', '3', '4', '5'],             # F7FE
    ['0', '9', '8', '7', '6'],             # EFFE
    ['P', 'O', 'I', 'U', 'Y'],             # DFFE
    ['ENTER', 'L', 'K', 'J', 'H'],         # BFFE
    ['SPACE', 'SYM', 'M', 'N', 'B'],       # 7FFE
]
KEYS = {k: (r, 1 << b) for r, row in enumerate(ROWS) for b, k in enumerate(row)}
# Kempston joystick bits (active high on port 31)
KEMP = {'J_RIGHT': 1, 'J_LEFT': 2, 'J_DOWN': 4, 'J_UP': 8, 'J_FIRE': 16}


class Tracer:
    """Minimal SkoolKit tracer: keyboard + optional Kempston input."""

    def __init__(self, kempston=False):
        self.keyboard = [0] * 8
        self.kempston = kempston
        self.kemp = 0
        self.border = 0
        self.outfe = 0

    def press(self, name):
        name = name.upper()
        if name in KEMP:
            self.kemp |= KEMP[name]
        else:
            r, m = KEYS[name]
            self.keyboard[r] |= m

    def release(self, name=None):
        if name is None:
            self.keyboard[:] = [0] * 8
            self.kemp = 0
            return
        name = name.upper()
        if name in KEMP:
            self.kemp &= ~KEMP[name]
        else:
            r, m = KEYS[name]
            self.keyboard[r] &= ~m

    def read_port(self, registers, port):
        if port % 2 == 0:
            h = (port // 256) ^ 0xFF
            v = 0x40
            i = 0
            while h:
                if h % 2:
                    v |= self.keyboard[i]
                h //= 2
                i += 1
            return v ^ 0xFF
        if self.kempston and (port & 0xFF) == 31:
            return self.kemp
        return 0xFF   # floating bus: no joystick connected


def scr_image(data, scale=1):
    """data: 6912 bytes (bitmap + attributes) -> PIL RGB image."""
    im = Image.new('RGB', (256, 192))
    px = im.load()
    for y in range(192):
        base = ((y & 0xC0) << 5) + ((y & 7) << 8) + ((y & 0x38) << 2)
        for cx in range(32):
            b = data[base + cx]
            a = data[6144 + (y // 8) * 32 + cx]
            br = 8 if a & 64 else 0
            ink, pap = PAL[(a & 7) + br], PAL[((a >> 3) & 7) + br]
            for bit in range(8):
                px[cx * 8 + bit, y] = ink if b & (0x80 >> bit) else pap
    if scale != 1:
        im = im.resize((256 * scale, 192 * scale), Image.NEAREST)
    return im


# ---------------------------------------------------------------- decoders
# w = width in bytes (8-px columns), h = height in pixel rows.
# fmt:
#   rows   row-major: row0 byte0..byte(w-1), row1 ...            (w*h bytes)
#   cols   column-major: column0 rows 0..h-1, column1 ...        (w*h bytes)
#   cells  8x8 char cells in reading order (left-right, top-bottom), 8 bytes each
#   cellcols  8x8 char cells column by column (top-bottom, then next column)
# mask (optional, rows/cols only):
#   ib  interleaved per byte, mask before graphic  (m g m g ...)
#   ia  interleaved per byte, mask after graphic   (g m g m ...)
#   bb  whole mask block before graphic block
#   ba  whole mask block after graphic block
# flip: rows stored bottom-up.

def item_size(fmt, w, h, mask=None):
    n = w * h
    return n * 2 if mask else n


def decode(mem, addr, fmt='rows', w=2, h=16, mask=None, flip=False,
           ink=(255, 255, 255, 255), show_mask=False):
    n = w * h

    def gbyte_index(col, y):
        if fmt == 'rows':
            i = y * w + col
        elif fmt == 'cols':
            i = col * h + y
        elif fmt == 'cells':
            i = ((y // 8) * w + col) * 8 + y % 8
        elif fmt == 'cellcols':
            i = (col * (h // 8) + y // 8) * 8 + y % 8
        else:
            raise ValueError(fmt)
        return i

    def fetch(i):
        if mask == 'ib':
            return mem[addr + 2 * i + 1], mem[addr + 2 * i]
        if mask == 'ia':
            return mem[addr + 2 * i], mem[addr + 2 * i + 1]
        if mask == 'bb':
            return mem[addr + n + i], mem[addr + i]
        if mask == 'ba':
            return mem[addr + i], mem[addr + n + i]
        return mem[addr + i], None

    im = Image.new('RGBA', (w * 8, h), (0, 0, 0, 0))
    px = im.load()
    for y in range(h):
        yy = h - 1 - y if flip else y
        for col in range(w):
            g, m = fetch(gbyte_index(col, y))
            for b in range(8):
                bit = 0x80 >> b
                if g & bit:
                    px[col * 8 + b, yy] = ink
                elif show_mask and m is not None and not (m & bit):
                    px[col * 8 + b, yy] = (90, 90, 90, 255)
    return im


def decode_masked(mem, gaddr, maddr, fmt='rows', w=2, h=16, flip=False, mask_set_transparent=True):
    """Graphic + separate mask -> RGBA: white ink, black opaque, transparent.
    maddr=None: unmasked frame (paper drawn black and opaque).
    mask_set_transparent: mask bit 1 = transparent (usual AND-mask convention)."""
    g = decode(mem, gaddr, fmt, w, h, None, flip)
    if maddr is None:
        bg = Image.new('RGBA', g.size, (0, 0, 0, 255))
        bg.alpha_composite(g)
        return bg
    mk = decode(mem, maddr, fmt, w, h, None, flip)      # mask bits 1 -> white
    gp, mp = g.load(), mk.load()
    out = Image.new('RGBA', g.size, (0, 0, 0, 0))
    op = out.load()
    for y in range(h):
        for x in range(w * 8):
            if gp[x, y][3]:
                op[x, y] = (255, 255, 255, 255)
            elif (mp[x, y][3] == 0) == mask_set_transparent:
                op[x, y] = (0, 0, 0, 255)
    return out


def block_frames(mem, blocks, fmt='rows', flip=False, mask_first=False):
    """blocks: list of {addr, w, h, n}. Layout per block: n graphics then n masks
    ([m..][g..] if mask_first). n=0 = one unmasked frame. Yields (addr, w, h, n, image)."""
    for b in blocks:
        a, w, h, n = b['addr'], b['w'], b['h'], b['n']
        fs = w * h
        if n == 0:
            yield a, w, h, 0, decode_masked(mem, a, None, fmt, w, h, flip)
            continue
        for k in range(n):
            g, m = a + k * fs, a + n * fs + k * fs
            if mask_first:
                g, m = m, g
            yield g, w, h, n, decode_masked(mem, g, m, fmt, w, h, flip)
