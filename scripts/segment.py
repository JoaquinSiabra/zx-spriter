"""Split a masked sprite bank into animation blocks [g0..gN-1][m0..mN-1].

  python3 -I segment.py MEM.bin START END --w 2 --heights 24/16 [--frames 8/6/4/3/2/1]
        [--mask-first] [--resync 512] [--tol 0] [-o blocks.json]

Test used: in a correct graphic/mask pair no ink pixel is transparent, i.e.
gfx AND mask == 0 on every byte (mask bit 1 = transparent), the mask must have at
least as many opaque pixels as the graphic has ink, and the graphic must have ink.
At each position it takes the option that starts the longest chain of valid blocks
(lookahead), and on ties the first in the order given, so list the heights/frames you
believe more likely first. Different combinations
with the same byte size (24x40x2 vs 24x20x4) can both pass: check the sheet.
--resync N: when nothing fits, scan up to N bytes ahead for the next valid block and
record the skipped bytes as a 'gap' (often unmasked frames or another format). Among
candidates it prefers the longest chain, then a gap that is a whole number of frames
(W*h for a listed height), then a whole number of rows, then the lowest address.
The test is symmetric: [m][g] also passes as [g][m] (rendered inverted). Decide the
order with sources.py --pc or by looking at the sheet, then use --mask-first.
Output JSON: [{"addr","w","h","n"} | {"gap": [start, end]}].
"""
import argparse, json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mem'); ap.add_argument('start'); ap.add_argument('end')
    ap.add_argument('--w', type=int, default=2)
    ap.add_argument('--heights', default='24/16')
    ap.add_argument('--frames', default='8/6/4/3/2/1')
    ap.add_argument('--mask-first', action='store_true')
    ap.add_argument('--resync', type=int, default=0)
    ap.add_argument('--tol', type=int, default=0, help='allowed ink-over-transparent pixels')
    ap.add_argument('--min-ink', type=int, default=8)
    ap.add_argument('-o', '--out', default='blocks.json')
    a = ap.parse_args()
    m = open(a.mem, 'rb').read()
    start, end, W = int(a.start, 0), int(a.end, 0), a.w
    HS = [int(x) for x in a.heights.split('/')]
    NS = [int(x) for x in a.frames.split('/')]
    pop = [bin(i).count('1') for i in range(256)]

    def valid(p, h, n):
        fs = W * h
        if p + 2 * n * fs > end:
            return False
        bad = ink = opaque = 0
        for k in range(n):
            g, mk = p + k * fs, p + n * fs + k * fs
            if a.mask_first:
                g, mk = mk, g
            for i in range(fs):
                x, y = m[g + i], m[mk + i]
                bad += pop[x & y]
                if bad > a.tol:
                    return False
                ink += pop[x]
                opaque += 8 - pop[y]
        return ink >= a.min_ink and opaque >= ink

    def options(p):
        return [(h, n) for h in HS for n in NS if valid(p, h, n)]

    def chain(p, depth=6):
        n = 0
        while n < depth and p < end:
            o = options(p)
            if not o:
                break
            p += 2 * W * o[0][0] * o[0][1]
            n += 1
        return n

    def best(p):
        opts = options(p)
        if len(opts) > 1:
            sc = [chain(p + 2 * W * h * n) for h, n in opts]
            top = max(sc)
            opts = [o for o, s in zip(opts, sc) if s == top] + [o for o, s in zip(opts, sc) if s != top]
        return opts

    out, p = [], start
    while p < end:
        opts = best(p)
        if not opts:
            cands = [q for q in range(p + 1, min(end, p + a.resync + 1)) if options(q)]
            q = max(cands, key=lambda q: (chain(q), any((q - p) % (W * h) == 0 for h in HS),
                                           (q - p) % W == 0, -q)) if cands else None
            if q is None:
                print('stop at 0x%04X' % p)
                break
            out.append({'gap': [p, q - 1]})
            print('0x%04X-0x%04X gap (%d bytes)' % (p, q - 1, q - p))
            p = q
            continue
        h, n = opts[0]
        out.append({'addr': p, 'w': W, 'h': h, 'n': n})
        alts = ', '.join('%dx%d' % o for o in opts[1:4])
        print('0x%04X %dx%d frames=%d%s' % (p, W * 8, h, n, ('   (also fits: ' + alts + ')') if alts else ''))
        p += 2 * W * h * n
    json.dump(out, open(a.out, 'w'), indent=1)
    nb = [b for b in out if 'addr' in b]
    print('end 0x%04X: %d blocks, %d frames -> %s' % (p, len(nb), sum(b['n'] for b in nb), a.out))


if __name__ == '__main__':
    main()
