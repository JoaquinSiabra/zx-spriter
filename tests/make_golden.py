"""Regenerate tests/golden.json from the tapes available.

  ZX_TAPES=/ruta/a/cintas python3 tests/make_golden.py [juego ...]

Only run it after an INTENTIONAL change in the output, and check the sheets first:
the golden file is what the regression tests compare against.
"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import regress


def main():
    names = sys.argv[1:] or list(regress.GAMES)
    golden = json.loads(regress.GOLDEN.read_text()) if regress.GOLDEN.exists() else {'games': {}}
    golden['skoolkit'] = regress.skoolkit_version()
    for n in names:
        if not regress.find_tape(regress.GAMES[n]):
            print('%s: no tape in %s, skipped' % (n, regress.tapes_dir())); continue
        with tempfile.TemporaryDirectory() as w:
            r = regress.run_game(n, w)
        r.pop('static')
        golden['games'][n] = r
        print('%s: %s' % (n, ', '.join('%s=%d' % (k, v[1]) for k, v in r['sets'].items())))
    regress.GOLDEN.write_text(json.dumps(golden, indent=1, sort_keys=True))
    print('->', regress.GOLDEN)


if __name__ == '__main__':
    main()
