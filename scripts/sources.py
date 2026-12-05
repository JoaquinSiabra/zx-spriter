"""Find where on-screen graphics come from, using a probe .pkl from drive.py.

  python3 -I sources.py PROBE.pkl [--window 16] [--depth 3] [--min 8]

For every instruction that writes to the screen bitmap it collects the data reads made
by the instructions just before it (same routine, --window bytes back). If a read
region was itself written during the probe (a pre-shift buffer, a work copy...),
it follows the writers of that region, up to --depth levels. Regions never written
during the probe are STATIC: those are the graphic sources (and tables) to inspect.
Prints a tree per screen writer and, at the end, the merged list of static regions.
"""
import argparse, collections, pickle


def runs(addrs, gap=1):
    addrs = sorted(addrs)
    out = []
    s = p = addrs[0]
    for x in addrs[1:]:
        if x > p + gap:
            out.append((s, p)); s = x
        p = x
    out.append((s, p))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pkl')
    ap.add_argument('--window', type=int, default=32)
    ap.add_argument('--depth', type=int, default=3)
    ap.add_argument('--min', type=int, default=8, help='ignore regions with fewer distinct bytes')
    ap.add_argument('--stack', action='store_true',
                    help='include accesses near SP (games that blit sprites with POP)')
    ap.add_argument('--pc', help='comma list of instruction addresses: print exactly what each one read')
    a = ap.parse_args()
    d = pickle.load(open(a.pkl, 'rb'))
    if a.pc:
        for pc in [int(x, 0) for x in a.pc.split(',')]:
            rs = [x for x in d['reads'].get(pc, {}) if not (pc <= x <= pc + 3)]
            print('pc %d:' % pc, ', '.join('0x%04X-0x%04X' % (s, e) for s, e in runs(rs, gap=4)) if rs else '-')
        return
    R, W = d['reads'], d['writes']
    if a.stack:
        for src, dst in ((d.get('sreads', {}), R), (d.get('swrites', {}), W)):
            for pc, c in src.items():
                t = dst.setdefault(pc, {})
                for k, v in c.items():
                    t[k] = t.get(k, 0) + v

    written_by = collections.defaultdict(set)
    for pc, c in W.items():
        for addr in c:
            written_by[addr].add(pc)

    def data_reads(pc_lo, pc_hi):
        """data reads of the instructions in [pc_lo-window, pc_hi]"""
        out = collections.Counter()
        for pc in range(pc_lo - a.window, pc_hi + 1):
            for addr, n in R.get(pc, {}).items():
                if not (pc <= addr <= pc + 3):        # skip operand fetches
                    out[addr] += n
        return out

    static = collections.Counter()

    def explore(pc, level, seen, lo=None):
        reads = data_reads(pc if lo is None else lo, pc)
        if not reads:
            return
        for s, e in runs(reads, gap=32):
            region = [x for x in reads if s <= x <= e]
            if len(region) < a.min:
                continue
            writers = set()
            for x in region:
                writers |= written_by.get(x, set())
            ind = '    ' * level
            tag = 'BUFFER' if writers else 'STATIC'
            print('%s%s %5d-%5d (0x%04X-0x%04X) distinct=%d reads=%d' % (
                ind, tag, s, e, s, e, len(region), sum(reads[x] for x in region)))
            if not writers:
                for x in region:
                    static[x] += reads[x]
            elif level < a.depth:
                done = []
                for w in sorted(writers):
                    if w in seen or w < 23296 or any(abs(w - x) <= a.window for x in done):
                        continue
                    group = [x for x in writers if w <= x <= w + a.window]
                    done.append(max(group))
                    print('%s    <- written by pc %s' % (ind, '/'.join(map(str, sorted(group)))))
                    explore(max(group), level + 2, seen | set(group), min(group))

    screen_writers = collections.Counter()
    attr_writers = collections.Counter()
    for pc, c in W.items():
        for addr, n in c.items():
            if 16384 <= addr < 22528:
                screen_writers[pc] += n
            elif 22528 <= addr < 23296:
                attr_writers[pc] += n

    print('== screen bitmap writers (pc: writes) ==')
    for pc, n in screen_writers.most_common():
        if pc < 16384:
            print('pc %d (ROM): %d writes' % (pc, n)); continue
        print('\npc %d: %d writes' % (pc, n))
        explore(pc, 1, {pc})
    print('\n== attribute writers ==')
    print(', '.join('pc %d:%d' % x for x in attr_writers.most_common(20)))

    print('\n== STATIC source regions (merged, gap<=64) ==')
    if static:
        for s, e in runs(static, gap=64):
            n = len([x for x in static if s <= x <= e])
            print('%5d-%5d (0x%04X-0x%04X) %5d bytes span, %5d distinct read' % (s, e, s, e, e - s + 1, n))


if __name__ == '__main__':
    main()
