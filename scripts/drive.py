"""Run a 48K snapshot in SkoolKit's simulator following a key script.

  python3 drive.py SNAPSHOT OUTDIR "STEP,STEP,..." [--kempston]

SNAPSHOT: .z80 / .sna / .szx (e.g. the one produced by tap2sna.py).
Steps (frames = 1/50 s):
  wait:N               run N frames
  key:K[+K...]:N       hold keys for N frames, then release them
  hold:K[+K...]        press keys and keep them pressed
  release[:K]          release one key (or all)
  poke:ADDR:VAL        write a byte (decimal or 0x..)
  shot:NAME            OUTDIR/NAME.png  (screen, x2)
  save:NAME            OUTDIR/NAME.z80  (snapshot to resume from later)
  dump:NAME            OUTDIR/NAME.bin  (64 KB memory image, ROM included)
  probe:N:NAME         run N frames in the Python simulator logging every memory
                       read/write per instruction -> OUTDIR/NAME.pkl
                       (analyse with sources.py). Keys keep working during the probe.
Key names: A-Z 0-9 ENTER SPACE CAPS SYM; with --kempston also J_LEFT J_RIGHT J_UP J_DOWN J_FIRE.
Tip: menus that play beeper music with interrupts disabled only poll keys between
notes: hold keys for 50-100 frames or poke the menu variable instead.
"""
import argparse, collections, os, pickle, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zxcommon import Tracer, scr_image
from skoolkit import CSimulator
from skoolkit.simulator import Simulator
from skoolkit.snapshot import Snapshot, write_snapshot
from skoolkit.simutils import from_snapshot, get_state

FRAME = 69888
SP, PC, T, IFF = 12, 24, 25, 26
STACK_WIN = 4   # accesses within SP-4..SP+4 are logged apart (push/pop/call/ret/interrupts)


class LogMem(list):
    """List-backed memory that logs data reads/writes by instruction address."""
    regs = None

    def __init__(self, data):
        super().__init__(data)
        self.reads = collections.defaultdict(collections.Counter)
        self.writes = collections.defaultdict(collections.Counter)
        self.sreads = collections.defaultdict(collections.Counter)
        self.swrites = collections.defaultdict(collections.Counter)

    def __getitem__(self, a):
        if isinstance(a, int) and a >= 23296:          # ignore ROM and screen reads
            r = self.regs
            (self.sreads if abs(a - r[SP]) <= STACK_WIN else self.reads)[r[PC]][a] += 1
        return list.__getitem__(self, a)

    def __setitem__(self, a, v):
        if isinstance(a, int) and a >= 16384:
            r = self.regs
            (self.swrites if abs(a - r[SP]) <= STACK_WIN else self.writes)[r[PC]][a] += 1
        list.__setitem__(self, a, v)


def run_probe(sim, tracer, frames, path):
    r = sim.registers
    lm = LogMem(sim.memory[:65536])
    ps = Simulator(lm, None, None, {'fast_djnz': False, 'fast_ldir': False})
    pr = ps.registers
    for i in range(len(pr)):
        pr[i] = r[i]
    LogMem.regs = pr
    ps.set_tracer(tracer)
    fd, ia = ps.frame_duration, ps.int_active
    end = pr[T] + frames * FRAME
    next_int = ((pr[T] + fd - ia) // fd) * fd
    ops = ps.opcodes
    while pr[T] < end:
        pc = pr[PC]
        ops[list.__getitem__(lm, pc)]()
        if pr[T] >= next_int:
            if pr[T] < next_int + ia:
                if pr[IFF]:
                    ps.accept_interrupt(pr, lm, pc)
            else:
                next_int += fd
    mem = bytes(list.__getitem__(lm, slice(0, 65536)))
    pickle.dump({'reads': {k: dict(v) for k, v in lm.reads.items()},
                 'writes': {k: dict(v) for k, v in lm.writes.items()},
                 'sreads': {k: dict(v) for k, v in lm.sreads.items()},
                 'swrites': {k: dict(v) for k, v in lm.swrites.items()},
                 'mem': mem}, open(path, 'wb'))
    # hand state back to the fast simulator
    sim.memory[0:65536] = mem
    for i in range(len(pr)):
        r[i] = pr[i]
    print('probe: %d instructions wrote, %d read -> %s' % (len(lm.writes), len(lm.reads), path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('snapshot'); ap.add_argument('outdir'); ap.add_argument('script')
    ap.add_argument('--kempston', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    snap = Snapshot.get(a.snapshot)
    sim = from_snapshot(CSimulator or Simulator, snap, {}, {}, {'fast_djnz': False, 'fast_ldir': False}, None)
    tr = Tracer(a.kempston)
    sim.set_tracer(tr)
    r, mem = sim.registers, sim.memory

    if not hasattr(sim, 'trace'):
        raise SystemExit('SkoolKit sin extensión C (CSimulator): reinstala skoolkit con pip')

    def advance(frames):
        sim.trace(r[PC], -1, 0, r[T] + frames * FRAME, 1, None, set(), tr.keyboard, None, None)
    for step in [s for s in a.script.split(',') if s]:
        p = step.split(':')
        op = p[0]
        if op == 'wait':
            advance(int(p[1]))
        elif op == 'key':
            ks = p[1].split('+')
            for k in ks: tr.press(k)
            advance(int(p[2]))
            for k in ks: tr.release(k)
        elif op == 'hold':
            for k in p[1].split('+'): tr.press(k)
        elif op == 'release':
            tr.release(p[1] if len(p) > 1 else None)
        elif op == 'poke':
            mem[int(p[1], 0)] = int(p[2], 0)
        elif op == 'shot':
            scr_image(mem[16384:23296], 2).save(os.path.join(a.outdir, p[1] + '.png'))
        elif op == 'save':
            ram, regs, state, machine = get_state(sim)
            write_snapshot(os.path.join(a.outdir, p[1] + '.z80'), ram, regs, state, machine)
        elif op == 'dump':
            open(os.path.join(a.outdir, p[1] + '.bin'), 'wb').write(bytes(mem[:65536]))
        elif op == 'probe':
            run_probe(sim, tr, int(p[1]), os.path.join(a.outdir, p[2] + '.pkl'))
        else:
            raise SystemExit('unknown step: ' + step)
    print('PC=%d' % r[PC])


if __name__ == '__main__':
    main()
