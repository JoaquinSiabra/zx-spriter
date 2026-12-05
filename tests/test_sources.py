"""sources.py on a hand-built probe: screen <- buffer <- static chain, stack filtering, --pc."""
import pickle, unittest
from helpers import *


def probe():
    reads, writes, sreads, swrites = {}, {}, {}, {}
    # pc 0x8300 copies buffer 0xA000.. to the screen; its data read is at pc 0x82FE
    reads[0x82FE] = {0xA000 + i: 5 for i in range(32)}
    writes[0x8300] = {0x4000 + i: 5 for i in range(32)}
    # pc 0x8200 (LDIR-like) fills the buffer from static data 0x9000..
    reads[0x8200] = {0x9000 + i: 1 for i in range(32)}
    writes[0x8200] = {0xA000 + i: 1 for i in range(32)}
    # operand fetch next to the pc: must be ignored
    reads[0x8201] = {0x8201: 3, 0x8202: 3}
    # sprite blitted with POP: data read as stack traffic by pc 0x8400 writing the screen
    sreads[0x83FE] = {0xC000 + i: 2 for i in range(16)}
    writes[0x8400] = {0x4100 + i: 2 for i in range(16)}
    # interrupt pushes near SP
    swrites[0x8999] = {0xFFF0: 1, 0xFFF1: 1}
    return {'reads': reads, 'writes': writes, 'sreads': sreads, 'swrites': swrites, 'mem': bytes(65536)}


class TestSources(TmpCase):
    def setUp(self):
        super().setUp()
        pickle.dump(probe(), open(self.tmp / 'p.pkl', 'wb'))

    def test_chain(self):
        out = run('sources.py', 'p.pkl', cwd=self.tmp).stdout
        self.assertIn('pc %d: 160 writes' % 0x8300, out)
        self.assertIn('BUFFER 40960-40991', out)
        self.assertIn('<- written by pc %d' % 0x8200, out)
        self.assertIn('STATIC 36864-36895', out)
        summary = out.split('STATIC source regions')[1]
        self.assertIn('36864-36895', summary)
        self.assertNotIn('49152', summary)                 # POP data hidden without --stack

    def test_stack_option(self):
        out = run('sources.py', 'p.pkl', '--stack', cwd=self.tmp).stdout
        summary = out.split('STATIC source regions')[1]
        self.assertIn('49152-49167', summary)

    def test_pc_listing(self):
        out = run('sources.py', 'p.pkl', '--pc', '0x82FE,0x8200,0x8201', cwd=self.tmp).stdout.splitlines()
        self.assertEqual(out[0], 'pc %d: 0xA000-0xA01F' % 0x82FE)
        self.assertEqual(out[1], 'pc %d: 0x9000-0x901F' % 0x8200)
        self.assertEqual(out[2], 'pc %d: -' % 0x8201)


if __name__ == '__main__':
    unittest.main()
