"""List and dump the blocks of a TZX or TAP tape image.

  python3 -I zxtape.py TAPE [--dump DIR] [--screens DIR]

--dump     writes every data block as blkNN_kind.bin (flag byte and checksum included)
--screens  renders every 6912-byte data block (a SCREEN$) as PNG (x1 and x3)
"""
import argparse, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zxcommon import scr_image


def parse_tzx(d):
    assert d[:8] == b'ZXTape!\x1a', 'not a TZX file'
    p = 10
    out = []
    while p < len(d):
        bid = d[p]; p += 1
        if bid == 0x10:
            ln = struct.unpack_from('<H', d, p + 2)[0]; p += 4
            out.append(('std', d[p:p + ln])); p += ln
        elif bid == 0x11:
            ln = d[p + 15] | d[p + 16] << 8 | d[p + 17] << 16; p += 18
            out.append(('turbo', d[p:p + ln])); p += ln
        elif bid == 0x12: p += 4; out.append(('tone', None))
        elif bid == 0x13: p += 1 + 2 * d[p]; out.append(('pulses', None))
        elif bid == 0x14:
            ln = d[p + 7] | d[p + 8] << 8 | d[p + 9] << 16; p += 10
            out.append(('pure', d[p:p + ln])); p += ln
        elif bid == 0x15:
            ln = d[p + 5] | d[p + 6] << 8 | d[p + 7] << 16; p += 8 + ln
            out.append(('direct-recording', None))
        elif bid == 0x18 or bid == 0x19:
            ln = struct.unpack_from('<I', d, p)[0]; p += 4 + ln
            out.append(('csw' if bid == 0x18 else 'generalized (not decoded)', None))
        elif bid == 0x20: p += 2; out.append(('pause', None))
        elif bid == 0x21: n = d[p]; out.append(('group: ' + d[p + 1:p + 1 + n].decode('latin1'), None)); p += 1 + n
        elif bid == 0x22: out.append(('group-end', None))
        elif bid == 0x23: p += 2; out.append(('jump', None))
        elif bid == 0x24: p += 2; out.append(('loop-start', None))
        elif bid == 0x25: out.append(('loop-end', None))
        elif bid == 0x26: p += 1 + 2 * struct.unpack_from('<H', d, p)[0]; out.append(('call-seq', None))
        elif bid == 0x27: out.append(('return', None))
        elif bid == 0x28: p += 2 + struct.unpack_from('<H', d, p)[0]; out.append(('select', None))
        elif bid == 0x2A: p += 4; out.append(('stop48', None))
        elif bid == 0x2B: p += 5; out.append(('signal-level', None))
        elif bid == 0x30: n = d[p]; out.append(('text: ' + d[p + 1:p + 1 + n].decode('latin1'), None)); p += 1 + n
        elif bid == 0x31: n = d[p + 1]; out.append(('message', None)); p += 2 + n
        elif bid == 0x32:
            ln = struct.unpack_from('<H', d, p)[0]
            q, fields = p + 3, []
            for _ in range(d[p + 2]):
                n = d[q + 1]
                fields.append(d[q + 2:q + 2 + n].decode('latin1', 'replace').replace('\r', ' '))
                q += 2 + n
            out.append(('archive-info: ' + ' | '.join(fields), None)); p += 2 + ln
        elif bid == 0x33: p += 1 + 3 * d[p]; out.append(('hardware', None))
        elif bid == 0x35: p += 20 + struct.unpack_from('<I', d, p + 16)[0]; out.append(('custom-info', None))
        elif bid == 0x5A: p += 9; out.append(('glue', None))
        else:
            raise SystemExit('unknown TZX block 0x%02X at offset %d' % (bid, p - 1))
    return out


def parse_tap(d):
    p, out = 0, []
    while p + 2 <= len(d):
        ln = struct.unpack_from('<H', d, p)[0]; p += 2
        out.append(('tap', d[p:p + ln])); p += ln
    return out


def describe(data):
    if len(data) == 19 and data[0] == 0:
        t = data[1]; name = data[2:12].decode('latin1')
        ln, p1, p2 = struct.unpack_from('<HHH', data, 12)
        kind = {0: 'Program', 1: 'NumArray', 2: 'CharArray', 3: 'Bytes'}.get(t, '?')
        extra = ' autostart=%d' % p1 if t == 0 and p1 < 32768 else (' start=%d' % p1 if t == 3 else '')
        return 'HEADER %s %r len=%d%s' % (kind, name, ln, extra)
    return 'DATA flag=%02X payload=%d%s' % (data[0], len(data) - 2,
                                           '  <- SCREEN$ size' if len(data) - 2 == 6912 else '')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tape')
    ap.add_argument('--dump')
    ap.add_argument('--screens')
    a = ap.parse_args()
    d = open(a.tape, 'rb').read()
    blocks = parse_tzx(d) if d[:8] == b'ZXTape!\x1a' else parse_tap(d)
    for i, (kind, data) in enumerate(blocks):
        if data is None:
            print('%2d %s' % (i, kind))
            continue
        print('%2d %-6s %6d  %s' % (i, kind, len(data), describe(data)))
        if a.dump:
            os.makedirs(a.dump, exist_ok=True)
            open(os.path.join(a.dump, 'blk%02d_%s.bin' % (i, kind)), 'wb').write(data)
        if a.screens and len(data) == 6914:
            os.makedirs(a.screens, exist_ok=True)
            im = scr_image(data[1:-1])
            im.save(os.path.join(a.screens, 'pantalla_blk%02d.png' % i))
            scr_image(data[1:-1], 3).save(os.path.join(a.screens, 'pantalla_blk%02d_x3.png' % i))


if __name__ == '__main__':
    main()
