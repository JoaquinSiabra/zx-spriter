"""Regression over real games against golden.json. Skipped when the tapes are not present
($ZX_TAPES or tests/cintas/). Slow-ish: about 10-30 s per game."""
import json, tempfile, unittest
from pathlib import Path
import regress


GOLD = json.loads(regress.GOLDEN.read_text()) if regress.GOLDEN.exists() else {'games': {}}


def make_test(name):
    def test(self):
        cfg = regress.GAMES[name]
        if not regress.find_tape(cfg):
            self.skipTest('no tape %s in %s' % (cfg['tape'], regress.tapes_dir()))
        gold = GOLD['games'].get(name)
        if not gold:
            self.skipTest('no golden for %s: run make_golden.py' % name)
        with tempfile.TemporaryDirectory() as w:
            r = regress.run_game(name, w)
        # 1. the probe still finds the known graphic areas
        for reg in cfg['expect_static']:
            self.assertTrue(regress.overlaps(reg, r['static']),
                            '%s: STATIC regions no longer cover 0x%04X-0x%04X' % (name, *reg))
        # 2. segmentation unchanged
        self.assertEqual(r['segments'], gold['segments'], name + ': segment.py output changed')
        # 3. exported pixels unchanged
        for k, v in gold['sets'].items():
            self.assertEqual(r['sets'].get(k), v, '%s/%s: exported graphics changed' % (name, k))
        # 4. emulation state (only comparable with the same SkoolKit version)
        if GOLD.get('skoolkit') == regress.skoolkit_version():
            self.assertEqual(r['mem_sha'], gold['mem_sha'], name + ': memory after drive.py changed')
    return test


class TestRegressionGames(unittest.TestCase):
    pass


for _n in regress.GAMES:
    setattr(TestRegressionGames, 'test_' + _n, make_test(_n))


if __name__ == '__main__':
    unittest.main()
