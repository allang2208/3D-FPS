"""Run only on request. No Engine, real saves, production keys, or live queue."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid
import zlib

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
AUDIT = PROJECT / 'Work' / 'QAUpdateAudit'
PS5 = os.path.join(os.environ['SystemRoot'], 'System32/WindowsPowerShell/v1.0/powershell.exe')
FLAGS = ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'RemoteSigned']
BIN = 'FPSGAME/Binaries/Win64/'
PAKS = 'FPSGAME/Content/Paks/'
GATE = BIN + 'QA.session'
MARKER = BIN + 'FPSGAME.qa'
LARGE = PAKS + 'pakchunk40-Windows.ucas'
ACTIVE = 'QAUpdater/Active'
APP = 'QAUpdater/Apply-Patch.ps1'
USERS = {
    'FPSGAME/Saved/SaveGames/Host_A.sav': b'world1 owner A inventory=4',
    'FPSGAME/Saved/SaveGames/Host_B.sav': b'world1 owner B inventory=3',
    'FPSGAME/Saved/SaveGames/Guest/Shadow.json': b'pending exchange id=11',
    'FPSGAME/Saved/SaveGames/Guest_Restore_A.sav': b'guest id=17 inventory=2',
    'FPSGAME/Saved/Config/Windows/GameUserSettings.ini': b'player',
    'FPSGAME/Saved/SaveGames/联机回执.bin': b'claimed transfer',
    'Saved/SaveGames/character.sav': b'other profile',
    'LocalAppData/FPSGAME/Saved/SaveGames/Profile.sav': b'outside archive',
    PAKS + 'local-note.txt': b'unmanaged, should stay',
    'QAUpdater/personal.txt': b'not a transaction',
    'FPSGAME/Binaries/Win64/extra.dll': b'unmanaged local file',
    'friends.txt': b'not part of the game',
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def payload(p):
    return json.loads(base64.b64decode(json.loads(p.read_bytes())['Payload']))


def network_revision(game):
    # Mirror the QA-specific part of FCrc::StrCrc32 (4-byte characters).
    # This does not model the rest of the engine handshake or start a game.
    identity = (game/MARKER).read_bytes().decode('ascii')
    v = payload(game/'version.json')
    expected = 'FPSQA1.{Number}.{Protocol}.{SaveFamily}.{Id}'.format(**v)
    must(identity == expected, 'mixed network stamp')
    return zlib.crc32(identity.encode('utf-32le')) & 0x7fffffff


def put(file, content):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(content)


def must(ok, msg):
    if not ok:
        raise AssertionError(msg)


def make_fixture(root, shell, cache):
    log = root / 'author.log'
    args = [shell, *FLAGS, '-File', HERE/'New-QAFixture.ps1', '-Sandbox', root, '-Cache', cache]
    with log.open('wb') as fp:
        ret = subprocess.run(args, stdout=fp, stderr=subprocess.STDOUT, timeout=100)
    must(ret.returncode == 0, 'synthetic build failed: ' + str(log))
    must(not (root/'builds/Patches/QA_000001_to_QA_000004').exists(), 'save family guard failed')


class Cases:
    def __init__(self, root):
        self.root = root
        self.results = {}
        self.baselines = {}
        self.calls = 0
        for n in (1, 2, 3):
            src = self.build(n)
            self.baselines[n] = {f.relative_to(src).as_posix(): digest(f)
                                 for f in src.rglob('*') if f.is_file()}
            must((src/MARKER).read_text().startswith('FPSQA1.%s.1.1.' % n), 'wrong release marker')
        must(len({self.baselines[n][MARKER] for n in self.baselines}) == 3, 'same network identity')
        must(len({network_revision(self.build(n)) for n in self.baselines}) == 3, 'same network revision')
        doc = payload(self.bundle(1, 3) / 'patch.json')
        self.delta = next(b for b in doc['Blobs'] if b['Mode']=='delta')
        must(0 < self.delta['Size'] < 65536, 'missing real small delta')
        self.summary = {'deltaBytes': self.delta['Size'], 'sampleBytes': 1048576, 'cases': self.results}

    def build(self, number):
        return self.root / ('builds/QA_%06d/Windows' % number)

    def bundle(self, a, b):
        return self.root / ('builds/Patches/QA_%06d_to_QA_%06d' % (a,b))

    def offer(self, game, a, b):
        src = self.bundle(a, b)
        return shutil.copytree(src, game/src.name)

    def install(self, label, offers=((1,3),), number=1):
        game = shutil.copytree(self.build(number), self.root / (label + ' 朋友'))
        for name, data in USERS.items():
            put(game/name, data)
        for pair in offers:
            self.offer(game, *pair)
        return game

    def launch(self, game, expect=0, cut=None, cmd=False, engine=PS5):
        env = os.environ.copy()
        env['LOCALAPPDATA'] = str(game/'LocalAppData')
        env['QA_SIM_SCRIPT'] = str(game/APP)
        if cut:
            # Set a debugger breakpoint in the disposable updater process only.
            # Exit without finally blocks, between two actual filesystem operations.
            lines = (game/APP).read_text(encoding='utf-8-sig').splitlines()
            hits = [i+1 for i,line in enumerate(lines) if cut in line]
            must(len(hits)==1, 'ambiguous breakpoint '+cut)
            env['QA_SIM_LINE'] = str(hits[0])
            action = ('$ErrorActionPreference="Stop"; $null=Set-PSBreakpoint -Script $env:QA_SIM_SCRIPT '
                      '-Line ([int]$env:QA_SIM_LINE) -Action { [Environment]::Exit(87) }; & $env:QA_SIM_SCRIPT')
            args = [PS5,*FLAGS,'-Command',action]
            expect = 87
        elif cmd:
            args = [os.environ['ComSpec'], '/d', '/c', 'Update.cmd']
        else:
            args = [engine,*FLAGS,'-File',game/APP]
        self.calls += 1
        log = self.root/('%03d-%s.log' % (self.calls,game.name.split(' ')[0]))
        with log.open('wb') as fp:
            ret = subprocess.run(args, timeout=75, env=env, cwd=game, input=b'\r\n',
                                 stdout=fp, stderr=subprocess.STDOUT)
        for name, data in USERS.items():
            must((game/name).read_bytes()==data, 'lost or modified user data: '+name)
        must(ret.returncode==expect, f'exit {ret.returncode}, expected {expect}, see {log.name}')

    def compare(self, game, n, skip=()):
        expected = self.baselines[n]
        for file, sha in expected.items():
            if file not in skip:
                must((game/file).is_file() and digest(game/file)==sha, f'{file} differs from build {n}')
        for file in set().union(*self.baselines.values()) - expected.keys() - set(skip):
            must(not (game/file).exists(), 'stale managed file '+file)
        must(not (game/ACTIVE).exists(), 'unexpected Active')
        must((game/GATE).read_bytes()==b'1', 'gate not released')
        if MARKER not in skip:
            must(network_revision(game)==network_revision(self.build(n)), 'inconsistent network revision')

    def run_case(self, label):
        if label=='sequential':
            game = self.install(label, [(1,2),(2,3)])
            self.launch(game,cmd=True)
            self.compare(game,2)
            self.launch(game,cmd=True)
            self.compare(game,3)
            self.launch(game)
            self.compare(game,3)
        elif label=='jump':
            game = self.install(label, [(1,2),(1,3)])
            self.launch(game)
            self.compare(game,3)
        elif label=='pwsh':
            game = self.install(label)
            self.launch(game,engine=shutil.which('pwsh'))
            self.compare(game,3)
        elif label=='inapplicable':
            game = self.install(label,[(1,3)],2)
            self.launch(game)
            self.compare(game,2)
        elif label in ('busy','locked','locked_commit'):
            game = self.install(label)
            path = {'busy':GATE,'locked':PAKS+'retired.pak','locked_commit':'version.json'}[label]
            with (game/path).open('rb') as f:
                self.launch(game,1)
            self.compare(game,1)
            self.launch(game)
            self.compare(game,3)
        elif label=='rollback_retry':
            game=self.install(label)
            with (game/'version.json').open('rb'):
                self.launch(game,cut='[IO.File]::Move($old,$live)')
            must((game/GATE).read_bytes()==b'0', 'rollback was not interrupted')
            self.detach(game)
            self.launch(game)
            self.compare(game,1)
        elif label=='cut_and_retry':
            game=self.install(label)
            self.launch(game,cut='Assert-QAInstalled $game $Next')
            self.launch(game)
            self.compare(game,3)
        elif label=='cut_during_prepare':
            game=self.install(label)
            self.launch(game,cut='[IO.Directory]::Move($stage,$active)')
            self.compare(game,1)
            self.launch(game)
            self.compare(game,3)
            must(not list((game/'QAUpdater').glob('Prepare-*')),'duplicate staged copy left behind')
        elif label=='cut_before_gate':
            game=self.install(label)
            self.launch(game,cut='Set-QAGate 48')
            self.detach(game)
            self.launch(game)
            self.compare(game,1)
        elif label=='lost_version':
            game=self.install(label)
            self.launch(game,cut='[IO.File]::Replace(')
            (game/'version.json').rename(game/'lost-version')
            self.detach(game)
            self.launch(game)
            self.compare(game,1)
        elif label.startswith('cut_'):
            game = self.install(label)
            line = {'cut_first':'[IO.File]::Move((Get-QAPath $active "$id.new"),$live)',
                    'cut_live':'Assert-QAInstalled $game $Next',
                    'cut_before':'[IO.File]::Replace(', 'cut_after':'Complete-QATransaction -JustVerified'}[label]
            self.launch(game,cut=line)
            must((game/GATE).read_bytes()==b'0' and (game/ACTIVE).exists(),'interruption not recorded')
            # No download is needed to recover either side of the commit point.
            self.detach(game)
            self.launch(game)
            self.compare(game,3 if label=='cut_after' else 1)
        elif label=='scratch':
            game=self.install(label)
            self.launch(game,cut='Complete-QATransaction -JustVerified')
            foreign=game/ACTIVE/'0.new'
            put(foreign,b'unrelated local data')
            self.launch(game)
            self.compare(game,3)
            must(any(p.read_bytes()==b'unrelated local data' for p in (game/'QAUpdater').rglob('0.new')),
                 'foreign file removed while cleaning up transaction')
        elif label=='foreign_active':
            game=self.install(label,[])
            put(game/ACTIVE/'notes.txt',b'not an update')
            self.launch(game,1)
            must((game/GATE).read_bytes()==b'1','foreign folder bricked game')
            must((game/ACTIVE/'notes.txt').read_bytes()==b'not an update','foreign notes removed')
        elif label=='junction':
            game=self.install(label)
            p=game/'FPSGAME/Plugins'
            env=dict(os.environ, QA_LINK=str(p), QA_TARGET=str(game/'FPSGAME/Saved/SaveGames'))
            subprocess.run([PS5,*FLAGS,'-Command',"$ErrorActionPreference='Stop'; $null=New-Item -ItemType Junction -Path $env:QA_LINK -Target $env:QA_TARGET"],
                           check=True,env=env,timeout=30)
            self.launch(game,1)
            self.compare(game,1)
            must(not (game/'FPSGAME/Saved/SaveGames/Test/new.bin').exists(),'wrote into saves via a junction')
        elif label=='signature':
            game=self.install(label)
            doc=game/self.bundle(1,3).name/'patch.json'
            data=json.loads(doc.read_bytes())
            sig=bytearray(base64.b64decode(data['Signature']))
            sig[0] ^= 1
            data['Signature']=base64.b64encode(sig).decode()
            doc.write_text(json.dumps(data),encoding='ascii')
            self.launch(game,1)
            self.compare(game,1)
        elif label=='no_offer_marker':
            game=self.install(label,[])
            put(game/MARKER,(self.build(3)/MARKER).read_bytes())
            self.launch(game,1)
            self.compare(game,1,[MARKER])
        elif label=='interrupted_foreign_backup':
            game=self.install(label)
            self.launch(game,cut='Complete-QATransaction -JustVerified')
            put(game/ACTIVE/'0.old',b'foreign replacement')
            self.launch(game)
            self.compare(game,3)
            must(any(p.read_bytes()==b'foreign replacement' for p in (game/'QAUpdater').rglob('0.old')),
                 'foreign backup removed')
        elif label=='mixed_transaction':
            game=self.install(label)
            self.launch(game,cut='Assert-QAInstalled $game $Next')
            record=game/ACTIVE/'after.json'
            good=record.read_bytes()
            put(record,(self.build(2)/'version.json').read_bytes())
            self.launch(game,1)
            must((game/GATE).read_bytes()==b'0' and (game/ACTIVE/'0.old').exists(),'released mixed transaction')
            put(record,good)
            self.detach(game)
            self.launch(game)
            self.compare(game,1)
        else:
            game = self.install(label)
            offer=game/self.bundle(1,3).name
            blob=offer/('%s.bin'%self.delta['Index'])
            bad={'bad_delta':blob,'bad_doc':offer/'patch.json','bad_version':offer/'version.json',
                 'bad_origin':game/LARGE,'bad_net':game/MARKER,'collision':game/PAKS/'added.pak',
                 'unknown_pak':game/PAKS/'mods/foreign.pak','bad_tool':game/'QAUpdater/hpatchz.exe',
                 'bad_old':game/PAKS/'retired.pak'}[label]
            old=bad.read_bytes() if bad.exists() else b'foreign'
            data=bytes([old[0]^1])+old[1:]
            put(bad,data)
            self.launch(game,1)
            must(bad.read_bytes()==data,'foreign or damaged file overwritten')
            self.compare(game,1,[bad.relative_to(game).as_posix()])

    def detach(self,game):
        offer=game/self.bundle(1,3).name
        offer.rename(game/'quarantined-patch')

    def run(self, names):
        for name in names:
            try:
                self.run_case(name)
                self.results[name]='PASS'
            except Exception as ex:
                self.results[name]=str(ex)
            print(name, self.results[name], flush=True)
            self.summary['processes']=self.calls
            (self.root/'report.json').write_text(json.dumps(self.summary,indent=2),encoding='utf-8')
        return 0 if set(self.results.values())=={'PASS'} else 1


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--cache',default='F:/FPSGAMEData/Caches/Authoring/FPSQA')
    parser.add_argument('--author',default=PS5)
    parser.add_argument('cases',nargs='*')
    opts=parser.parse_args()
    root=AUDIT/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:5])
    root.mkdir(parents=True,exist_ok=False)
    print(root,flush=True)
    make_fixture(root,opts.author,Path(opts.cache).resolve())
    names=opts.cases or ('sequential jump inapplicable busy locked locked_commit cut_first cut_live '
                         'cut_before cut_after scratch foreign_active bad_delta bad_doc bad_version bad_origin '
                         'bad_net collision unknown_pak bad_tool bad_old rollback_retry cut_and_retry '
                         'cut_during_prepare cut_before_gate lost_version junction signature no_offer_marker '
                         'interrupted_foreign_backup mixed_transaction').split()
    if not opts.cases and shutil.which('pwsh'):
        names.append('pwsh')
    raise SystemExit(Cases(root).run(names))
