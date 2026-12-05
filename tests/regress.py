"""Regression pipeline over real games (tapes are NOT part of the repo: copyright).

Each game: tape -> tap2sna (load simulation) -> drive.py (to gameplay, dump) ->
segment.py (if configured) -> export.py -> pixel hashes; plus a probe + sources.py whose
STATIC regions must overlap the known graphic areas.

Tapes are looked up in $ZX_TAPES or tests/cintas/ (zip or tzx, names in GAMES).
"""
import json, os, re, shutil, subprocess, sys, zipfile
from pathlib import Path
from helpers import SCRIPTS, run, sha, png_pixels_sha

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / 'golden.json'

GB_MENU = ('wait:300,key:1:60,wait:100,key:ENTER:60,wait:150,key:SPACE:60,wait:150,'
           'key:O:30,wait:60,key:P:30,wait:60,key:M:30,wait:60,key:N:30,wait:150,'
           'key:Y:30,wait:150,key:SPACE:30,wait:200,key:0:30,wait:200,')

GAMES = {
    'monty': {
        'tape': 'MontyOnTheRun.tzx.zip', 'member': 'Monty On The Run - Side 1.tzx',
        'drive': 'wait:100,poke:43986:2,key:SPACE:400,wait:200,dump:mem',
        'probe': 'wait:100,poke:43986:2,hold:SPACE,probe:300:p', 'probe_stack': False,
        'expect_static': [[0x6000, 0x83FF], [0xBAA8, 0xBDA7], [0xDC00, 0xDFB7]],
        'segments': [],
        'sets': [
            {'name': 'sprites', 'addr': 24576, 'count': 288, 'fmt': 'cols', 'w': 2, 'h': 16},
            {'name': 'tiles', 'addr': 56320, 'count': 119, 'fmt': 'rows', 'w': 1, 'h': 8},
            {'name': 'fuente', 'addr': 47784, 'count': 96, 'fmt': 'rows', 'w': 1, 'h': 8, 'first': 32},
            {'name': 'kit', 'addr': 37848, 'count': 22, 'fmt': 'cells', 'w': 2, 'h': 16},
            {'name': 'intro', 'addr': 40567, 'count': 8, 'fmt': 'cells', 'w': 3, 'h': 32}],
    },
    'jack': {
        'tape': 'JackTheNipper.tzx.zip', 'member': 'Jack The Nipper.tzx',
        'drive': 'wait:150,key:0:60,wait:200,dump:mem',
        'probe': 'wait:150,key:0:60,wait:50,hold:P,probe:300:p', 'probe_stack': False,
        'expect_static': [[0xE000, 0xFEE7], [0x7500, 0x7CFF]],
        'segments': [
            {'name': 'bancoA', 'start': '0xE000', 'end': '0xEC40', 'args': ['--w', '2', '--heights', '24/16']},
            {'name': 'bancoB', 'start': '0xEC40', 'end': '0xFF00',
             'args': ['--w', '3', '--heights', '24/32/40', '--frames', '4/2/1', '--resync', '256']}],
        'sets': [
            {'name': 'tiles', 'addr': 0x7500, 'count': 256, 'fmt': 'rows', 'w': 1, 'h': 8},
            {'name': 'bancoA', 'blocks': 'bancoA.json', 'flip': True},
            {'name': 'bancoB', 'blocks': 'bancoB.json', 'flip': True}],
    },
    'greenberet': {
        'tape': 'GreenBeret.tzx.zip', 'member': 'Green Beret.tzx',
        'drive': GB_MENU + 'hold:M,wait:250,release,dump:mem',
        'probe': GB_MENU + 'hold:M,wait:250,release,hold:P,probe:300:p', 'probe_stack': True,
        'expect_static': [[0x8800, 0x90FF], [0x7048, 0x7847]],
        'segments': [],
        'sets': [
            {'name': 'tiles', 'addr': 0x7048, 'count': 256, 'fmt': 'rows', 'w': 1, 'h': 8},
            {'name': 'fuente', 'addr': 0x7D00, 'count': 96, 'fmt': 'rows', 'w': 1, 'h': 8}],
    },
}


TAP2SNA = 'import sys; from skoolkit.tap2sna import main; main(sys.argv[1:])'


def tapes_dir():
    return Path(os.environ.get('ZX_TAPES', HERE / 'cintas'))


def find_tape(cfg):
    p = tapes_dir() / cfg['tape']
    return p if p.exists() else None


def skoolkit_version():
    import skoolkit
    return skoolkit.VERSION


def extract_tape(src, member, dst):
    if src.suffix.lower() == '.zip':
        with zipfile.ZipFile(src) as z:
            name = member if member in z.namelist() else next(n for n in z.namelist() if n.lower().endswith(('.tzx', '.tap')))
            dst.write_bytes(z.read(name))
    else:
        shutil.copy(src, dst)


def static_regions(text):
    part = text.split('STATIC source regions')[1]
    return [[int(a), int(b)] for a, b in re.findall(r'^\s*(\d+)-(\d+) ', part, re.M)]


def run_game(name, work):
    cfg = GAMES[name]
    work = Path(work); work.mkdir(parents=True, exist_ok=True)
    tape = work / 'juego.tzx'
    extract_tape(find_tape(cfg), cfg.get('member'), tape)
    # tap2sna through the installed package: works even if tap2sna.py is not on PATH
    p = subprocess.run([sys.executable, '-c', TAP2SNA, '-c', 'finish-tape=1', str(tape), str(work / 'carga.z80')],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise AssertionError('tap2sna failed: ' + p.stdout[-500:] + p.stderr[-500:])
    run('drive.py', 'carga.z80', 'run', cfg['drive'], cwd=work)
    mem = (work / 'run' / 'mem.bin').read_bytes()
    res = {'mem_sha': sha(mem), 'segments': {}, 'sets': {}}
    for s in cfg['segments']:
        run('segment.py', 'run/mem.bin', s['start'], s['end'], *s['args'], '-o', s['name'] + '.json', cwd=work)
        res['segments'][s['name']] = json.loads((work / (s['name'] + '.json')).read_text())
    spec = {'title': name, 'memory': 'run/mem.bin', 'sets': cfg['sets']}
    (work / 'spec.json').write_text(json.dumps(spec))
    run('export.py', 'spec.json', 'out', cwd=work)
    for s in cfg['sets']:
        res['sets'][s['name']] = list(png_pixels_sha(work / 'out' / s['name']))
    run('drive.py', 'carga.z80', 'probe', cfg['probe'], cwd=work)
    args = ['probe/p.pkl'] + (['--stack'] if cfg['probe_stack'] else [])
    res['static'] = static_regions(run('sources.py', *args, cwd=work).stdout)
    return res


def overlaps(region, statics):
    a, b = region
    return any(s <= b and e >= a for s, e in statics)
