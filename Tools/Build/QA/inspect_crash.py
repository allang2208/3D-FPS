"""Offline crash analyzer for FPSGAME packaged QA builds.

Resolves raw PCallStack addresses via Windows dbghelp.dll using the exact
version-matched FPSGAME.pdb (matched by PE/Minidump RSDS GUID + Age or QA label),
extracts Gameplay <GameData>, GPU/DRED hints, CrashSummary, and filtered pre-crash
logs, and writes a readable Markdown DiagnosticReport.
"""
from __future__ import annotations

import argparse
import ctypes
import glob
import json
import os
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET


NOISE_LOG_PATTERNS = (
    'RecursiveApplyAdjuster failed, likely because we are clearing the level.',
)


class SYMBOL_INFOW(ctypes.Structure):
    _fields_ = [
        ('SizeOfStruct', ctypes.c_uint32),
        ('TypeIndex', ctypes.c_uint32),
        ('Reserved', ctypes.c_uint64 * 2),
        ('Index', ctypes.c_uint32),
        ('Size', ctypes.c_uint32),
        ('ModBase', ctypes.c_uint64),
        ('Flags', ctypes.c_uint32),
        ('Value', ctypes.c_uint64),
        ('Address', ctypes.c_uint64),
        ('Register', ctypes.c_uint32),
        ('Scope', ctypes.c_uint32),
        ('Tag', ctypes.c_uint32),
        ('NameLen', ctypes.c_uint32),
        ('MaxNameLen', ctypes.c_uint32),
        ('Name', ctypes.c_wchar * 1024),
    ]


class IMAGEHLP_LINEW64(ctypes.Structure):
    _fields_ = [
        ('SizeOfStruct', ctypes.c_uint32),
        ('Key', ctypes.c_void_p),
        ('LineNumber', ctypes.c_uint32),
        ('FileName', ctypes.c_wchar_p),
        ('Address', ctypes.c_uint64),
    ]


def find_dbghelp(qa_root: Path, engine_root: Path) -> str:
    candidates = [
        qa_root / 'Current/Windows/Engine/Binaries/ThirdParty/DbgHelp/dbghelp.dll',
        engine_root / 'Engine/Binaries/ThirdParty/DbgHelp/dbghelp.dll',
        Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/dbghelp.dll',
    ]
    for p in candidates:
        if p.is_file():
            return str(p)
    return 'dbghelp.dll'


def parse_pe_codeview(exe_path: Path) -> dict | None:
    if not exe_path.is_file():
        return None
    try:
        with exe_path.open('rb') as f:
            hdr = f.read(4096)
            if len(hdr) < 0x100:
                return None
            pe_off = struct.unpack_from('<I', hdr, 0x3C)[0]
            f.seek(pe_off)
            if f.read(4) != b'PE\x00\x00':
                return None
            _machine, nsec, timestamp = struct.unpack('<HHI', f.read(8))
            f.seek(pe_off + 20)
            opt_sz = struct.unpack('<H', f.read(2))[0]
            opt_start = pe_off + 24
            f.seek(opt_start)
            magic = struct.unpack('<H', f.read(2))[0]
            dd_off = opt_start + (112 if magic == 0x20B else 96)
            f.seek(dd_off + 6 * 8)
            dbg_rva, dbg_sz = struct.unpack('<II', f.read(8))
            if dbg_rva == 0 or dbg_sz < 28:
                return None
            f.seek(opt_start + opt_sz)
            secs = []
            for _ in range(nsec):
                _name, vsz, va, rsz, rptr = struct.unpack('<8sIIII', f.read(24))
                f.seek(16, os.SEEK_CUR)
                secs.append((va, max(vsz, rsz), rptr))

            def rva_to_off(rva: int) -> int:
                for va, sz, rptr in secs:
                    if va <= rva < va + sz:
                        return rptr + (rva - va)
                return -1

            dbg_off = rva_to_off(dbg_rva)
            if dbg_off < 0:
                return None
            for i in range(dbg_sz // 28):
                f.seek(dbg_off + i * 28)
                _ch, _ts, _maj, _min, dtype, dsz, _rva, ptr = struct.unpack('<IIHHIIII', f.read(28))
                if dtype == 2 and dsz >= 24 and ptr > 0:
                    f.seek(ptr)
                    raw = f.read(min(dsz, 512))
                    if raw[:4] == b'RSDS':
                        guid = _format_ms_guid(raw[4:20])
                        age = struct.unpack_from('<I', raw, 20)[0]
                        name = raw[24:].split(b'\x00', 1)[0].decode('utf-8', errors='replace')
                        return {'pdbGuid': guid, 'pdbAge': age, 'peTimestamp': timestamp, 'pdbName': name}
    except OSError:
        return None
    return None


def _format_ms_guid(b: bytes) -> str:
    d1, d2, d3 = struct.unpack_from('<IHH', b, 0)
    d4 = b[8:16].hex().upper()
    return f'{d1:08X}{d2:04X}{d3:04X}{d4}'


def parse_minidump(dmp_path: Path) -> dict:
    info: dict = {
        'present': False,
        'moduleSize': 0,
        'moduleBase': 0,
        'pdbGuid': '',
        'pdbAge': 0,
        'threadId': None,
        'exceptionCode': None,
        'exceptionAddr': None,
        'ripRva': None,
    }
    if not dmp_path.is_file():
        return info
    data = dmp_path.read_bytes()
    if len(data) < 32 or data[:4] != b'MDMP':
        return info
    info['present'] = True
    _sig, _ver, num_streams, dir_rva = struct.unpack_from('<4sIII', data, 0)
    streams = {}
    for i in range(num_streams):
        stype, dsize, rva = struct.unpack_from('<III', data, dir_rva + i * 12)
        streams[stype] = (rva, dsize)

    if 4 in streams:  # ModuleListStream
        mod_rva, _ = streams[4]
        nmods = struct.unpack_from('<I', data, mod_rva)[0]
        for i in range(nmods):
            off = mod_rva + 4 + i * 108
            base, size, _csum, ts, name_rva = struct.unpack_from('<QIIII', data, off)
            nlen = struct.unpack_from('<I', data, name_rva)[0]
            mname = data[name_rva + 4 : name_rva + 4 + nlen].decode('utf-16-le', errors='ignore')
            if mname.lower().endswith('fpsgame.exe'):
                info['moduleBase'] = base
                info['moduleSize'] = size
                info['peTimestamp'] = ts
                # CvRecord (MINIDUMP_LOCATION_DESCRIPTOR) is at offset 76 inside MINIDUMP_MODULE
                # (Base:8 + Size:4 + Checksum:4 + Timestamp:4 + NameRva:4 + VS_FIXEDFILEINFO:52 = 76)
                cv_sz, cv_rva = struct.unpack_from('<II', data, off + 76)
                if cv_sz >= 24 and cv_rva > 0 and cv_rva + cv_sz <= len(data):
                    cv = data[cv_rva : cv_rva + cv_sz]
                    if cv[:4] == b'RSDS':
                        info['pdbGuid'] = _format_ms_guid(cv[4:20])
                        info['pdbAge'] = struct.unpack_from('<I', cv, 20)[0]
                break

    if 6 in streams:  # ExceptionStream
        exc_rva, _ = streams[6]
        tid, _al, ecode, _eflags, _erec, eaddr, _np = struct.unpack_from('<IIIIQQI', data, exc_rva)
        info['threadId'] = tid
        info['exceptionCode'] = ecode
        info['exceptionAddr'] = eaddr
        ctx_sz, ctx_rva = struct.unpack_from('<II', data, exc_rva + 160)
        if ctx_sz >= 0x100 and ctx_rva + 0x100 <= len(data):
            rip = struct.unpack_from('<Q', data, ctx_rva + 0xF8)[0]
            info['rip'] = rip
            if info['moduleBase'] and rip >= info['moduleBase']:
                info['ripRva'] = rip - info['moduleBase']
    return info


def parse_crash_xml(xml_path: Path) -> dict:
    res: dict = {'gameData': {}, 'pcallstack': [], 'callstack': ''}
    if not xml_path.is_file():
        return res
    raw = xml_path.read_text(encoding='utf-8', errors='replace')
    try:
        root = ET.fromstring(raw)
        rp = root.find('RuntimeProperties')
        if rp is not None:
            for tag in (
                'CrashType',
                'ErrorMessage',
                'CallStack',
                'PCallStack',
                'SecondsSinceStart',
                'BuildConfiguration',
                'EngineVersion',
                'CommandLine',
                'GameStateName',
                'IsAssert',
                'IsEnsure',
                'IsGPUCrash',
                'MemoryStats.UsedPhysical',
                'MemoryStats.AvailablePhysical',
                'MemoryStats.PeakUsedPhysical',
            ):
                el = rp.find(tag)
                if el is not None and el.text:
                    res[tag] = el.text.strip()
        gd = root.find('GameData')
        if gd is not None:
            for child in gd:
                if child.text is not None:
                    res['gameData'][child.tag] = child.text.strip()
    except ET.ParseError:
        for tag in ('CrashType', 'ErrorMessage', 'PCallStack', 'SecondsSinceStart', 'BuildConfiguration', 'EngineVersion'):
            m = re.search(rf'<{re.escape(tag)}>(.*?)</{re.escape(tag)}>', raw, re.S)
            if m:
                res[tag] = m.group(1).strip()

    if res.get('PCallStack'):
        res['pcallstack'] = [ln.strip() for ln in res['PCallStack'].splitlines() if ln.strip()]
    return res


def detect_qa_label_from_log(log_path: Path) -> tuple[str, str]:
    if not log_path.is_file():
        return '', ''
    try:
        with log_path.open('r', encoding='utf-8', errors='replace') as f:
            for idx, line in enumerate(f):
                if idx > 1500:
                    break
                m = re.search(r'FPSGAME QA release (FPSQA1\.(\d+)\.[^\s]+)', line)
                if m:
                    return f'QA_{int(m.group(2)):06d}', m.group(1)
    except OSError:
        pass
    return '', ''


def match_pdb(
    explicit_pdb: str | None,
    qa_label: str,
    dmp_info: dict,
    qa_root: Path,
    archive_root: Path,
    project_root: Path,
) -> tuple[Path | None, str]:
    want_guid = (dmp_info.get('pdbGuid') or '').upper()
    want_age = dmp_info.get('pdbAge')

    if explicit_pdb:
        p = Path(explicit_pdb)
        if p.is_file():
            return p, 'explicit --pdb'
        return None, f'explicit --pdb not found: {explicit_pdb}'

    # 1. Exact GUID+Age scan across local and Y-drive Symbols metadata
    meta_globs = [
        qa_root / 'Symbols/*/symbols.json',
        archive_root / 'Symbols/*/symbols.json',
    ]
    if want_guid:
        for pat in meta_globs:
            for mp in sorted(glob.glob(str(pat)), reverse=True):
                try:
                    meta = json.loads(Path(mp).read_text(encoding='utf-8-sig'))
                    if (meta.get('pdbGuid') or '').upper() == want_guid and (
                        not want_age or int(meta.get('pdbAge', 0)) == int(want_age)
                    ):
                        pdb = Path(mp).parent / 'FPSGAME.pdb'
                        if pdb.is_file():
                            return pdb, f'exact GUID+Age match ({meta.get("label", Path(mp).parent.name)})'
                except Exception:
                    continue

    # 2. Label match in local/archive Symbols
    if qa_label:
        for base in (qa_root / 'Symbols' / qa_label, archive_root / 'Symbols' / qa_label):
            pdb = base / 'FPSGAME.pdb'
            if pdb.is_file():
                meta_p = base / 'symbols.json'
                if want_guid and meta_p.is_file():
                    try:
                        meta = json.loads(meta_p.read_text(encoding='utf-8-sig'))
                        if (meta.get('pdbGuid') or '').upper() != want_guid:
                            continue
                    except Exception:
                        pass
                return pdb, f'QA label match ({qa_label})'

    # 3. Current project Binaries/Win64/FPSGAME.pdb (verify EXE CodeView GUID if available)
    proj_exe = project_root / 'Binaries/Win64/FPSGAME.exe'
    proj_pdb = project_root / 'Binaries/Win64/FPSGAME.pdb'
    if proj_pdb.is_file():
        cv = parse_pe_codeview(proj_exe)
        if want_guid and cv and cv.get('pdbGuid'):
            if cv['pdbGuid'].upper() == want_guid and (not want_age or int(cv['pdbAge']) == int(want_age)):
                return proj_pdb, 'exact GUID+Age match (project Binaries/Win64)'
        elif not want_guid:
            return proj_pdb, 'fallback (project Binaries/Win64, GUID unchecked)'

    # 4. Symbols/Current fallback
    cur_pdb = qa_root / 'Symbols/Current/FPSGAME.pdb'
    if cur_pdb.is_file():
        return cur_pdb, 'fallback (Symbols/Current; WARNING: verify GUID match)'

    if proj_pdb.is_file():
        return proj_pdb, 'WARNING: project Binaries/Win64 PDB GUID DOES NOT MATCH minidump; line numbers may be stale'

    return None, 'no matching FPSGAME.pdb found'


class PdbResolver:
    def __init__(self, dbghelp_path: str, pdb_path: Path, module_size: int):
        self.dbg = ctypes.WinDLL(dbghelp_path)
        self.dbg.SymSetOptions.argtypes = [ctypes.c_uint32]
        self.dbg.SymSetOptions(0x10 | 0x2 | 0x4)  # SYMOPT_LOAD_LINES | SYMOPT_UNDNAME | SYMOPT_DEFERRED_LOADS
        self.handle = ctypes.c_void_p(0x5A5A)
        self.dbg.SymInitializeW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_bool]
        self.dbg.SymInitializeW.restype = ctypes.c_bool
        self.dbg.SymLoadModuleExW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_uint64,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
        ]
        self.dbg.SymLoadModuleExW.restype = ctypes.c_uint64
        self.dbg.SymFromAddrW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint64,
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(SYMBOL_INFOW),
        ]
        self.dbg.SymFromAddrW.restype = ctypes.c_bool
        self.dbg.SymGetLineFromAddrW64.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint64,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(IMAGEHLP_LINEW64),
        ]
        self.dbg.SymGetLineFromAddrW64.restype = ctypes.c_bool
        self.dbg.SymCleanup.argtypes = [ctypes.c_void_p]

        self.base = 0x140000000
        self.ready = False
        if self.dbg.SymInitializeW(self.handle, str(pdb_path.parent), False):
            # SymLoadModuleExW can load a standalone .pdb directly when DllSize is provided.
            size = module_size if module_size > 0 else 0x20000000
            loaded = self.dbg.SymLoadModuleExW(self.handle, None, str(pdb_path), 'FPSGAME', self.base, size, None, 0)
            self.ready = loaded != 0

    def resolve(self, rva: int) -> tuple[str, int, str, int]:
        if not self.ready:
            return '', 0, '', 0
        addr = self.base + rva
        si = SYMBOL_INFOW()
        si.SizeOfStruct = 88
        si.MaxNameLen = 1024
        disp = ctypes.c_uint64(0)
        ok = self.dbg.SymFromAddrW(self.handle, addr, ctypes.byref(disp), ctypes.byref(si))
        name = si.Name if ok else ''
        li = IMAGEHLP_LINEW64()
        li.SizeOfStruct = ctypes.sizeof(li)
        ldisp = ctypes.c_uint32(0)
        lok = self.dbg.SymGetLineFromAddrW64(self.handle, addr, ctypes.byref(ldisp), ctypes.byref(li))
        fname = li.FileName if (lok and li.FileName) else ''
        lineno = int(li.LineNumber) if lok else 0
        return name, int(disp.value), fname, lineno

    def close(self):
        try:
            self.dbg.SymCleanup(self.handle)
        except Exception:
            pass


def extract_log_highlights(log_path: Path, tail_count: int = 35) -> tuple[list[str], list[str], int]:
    if not log_path.is_file():
        return [], [], 0
    lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
    gpu_or_fatal = []
    filtered = []
    suppressed = 0
    for ln in lines:
        if any(pat in ln for pat in NOISE_LOG_PATTERNS):
            suppressed += 1
            continue
        filtered.append(ln)
        if re.search(r'(LogD3D12RHI: Error:|GPU Crash|DRED|Device Removed|Fatal error:|Ensure condition failed|Assertion failed|Unhandled Exception)', ln, re.I):
            gpu_or_fatal.append(ln)
    return gpu_or_fatal[-20:], filtered[-tail_count:], suppressed


def inspect_one_crash(
    crash_dir: Path,
    qa_root: Path,
    archive_root: Path,
    project_root: Path,
    engine_root: Path,
    explicit_pdb: str | None,
    write_report: bool,
    out_file: Path | None,
) -> dict:
    xml_path = crash_dir / 'CrashContext.runtime-xml'
    dmp_path = crash_dir / 'UEMinidump.dmp'
    log_path = crash_dir / 'FPSGAME.log'

    xml_info = parse_crash_xml(xml_path)
    dmp_info = parse_minidump(dmp_path)
    gd = xml_info.get('gameData', {})

    qa_label = gd.get('FPSGAME.QALabel', '')
    qa_identity = gd.get('FPSGAME.QAIdentity', '')
    if not qa_label:
        qa_label, qa_identity_log = detect_qa_label_from_log(log_path)
        if not qa_identity:
            qa_identity = qa_identity_log

    pdb_path, pdb_reason = match_pdb(explicit_pdb, qa_label, dmp_info, qa_root, archive_root, project_root)
    dbghelp = find_dbghelp(qa_root, engine_root)

    resolved_frames = []
    resolver = PdbResolver(dbghelp, pdb_path, dmp_info.get('moduleSize', 0)) if pdb_path else None
    try:
        for frame in xml_info.get('pcallstack', []):
            m = re.match(r'^(\S+)\s+0x([0-9a-fA-F]+)\s+\+\s+([0-9a-fA-F]+)', frame)
            if m and m.group(1).upper() == 'FPSGAME' and resolver and resolver.ready:
                off = int(m.group(3), 16)
                name, disp, fname, lineno = resolver.resolve(off)
                if name:
                    loc = f' [{fname}:{lineno}]' if fname else ''
                    resolved_frames.append(f'FPSGAME+0x{off:x}: {name} +0x{disp:x}{loc}')
                else:
                    resolved_frames.append(f'FPSGAME+0x{off:x}: <unresolved>')
            else:
                resolved_frames.append(frame)
    finally:
        if resolver:
            resolver.close()

    gpu_lines, log_tail, suppressed = extract_log_highlights(log_path)

    # Check sibling CrashSummary_*.txt or LastCrashSummary.txt
    summary_text = ''
    parent_crashes = crash_dir.parent
    summaries = sorted(parent_crashes.glob('CrashSummary_*.txt'), key=lambda p: p.stat().st_mtime, reverse=True)
    if summaries:
        # Pick summary written within 120s of crash_dir mtime
        cmtime = crash_dir.stat().st_mtime
        for sp in summaries:
            if abs(sp.stat().st_mtime - cmtime) <= 120:
                summary_text = sp.read_text(encoding='utf-8-sig', errors='replace')
                break

    md = []
    md.append(f'# FPSGAME Crash Diagnostic Report — `{crash_dir.name}`')
    md.append('')
    md.append('## Overview')
    md.append(f'- **CrashDir**: `{crash_dir}`')
    md.append(f'- **CrashType**: `{xml_info.get("CrashType", "Unknown")}` (Assert=`{xml_info.get("IsAssert", "false")}`, Ensure=`{xml_info.get("IsEnsure", "false")}`, GPUCrash=`{xml_info.get("IsGPUCrash", "false")}`)')
    md.append(f'- **QA Build**: `{qa_label or "Unknown"}` (`{qa_identity or "N/A"}`) | Config=`{xml_info.get("BuildConfiguration", "Unknown")}` | Engine=`{xml_info.get("EngineVersion", "Unknown")}`')
    md.append(f'- **Uptime**: `{xml_info.get("SecondsSinceStart", "?")}` s')
    if dmp_info.get('present'):
        ecode = dmp_info.get('exceptionCode')
        eaddr = dmp_info.get('exceptionAddr')
        md.append(f'- **Minidump**: Thread=`{dmp_info.get("threadId")}` Code=`0x{ecode:08X}` Addr=`0x{eaddr:016X}` PDB_GUID=`{dmp_info.get("pdbGuid")}` Age=`{dmp_info.get("pdbAge")}`')
    md.append(f'- **Symbol Resolution**: `{pdb_path or "NONE"}` ({pdb_reason})')
    md.append('')

    err_msg = xml_info.get('ErrorMessage', '').strip()
    if err_msg:
        md.append('## Error Message')
        md.append('```text')
        md.append(err_msg)
        md.append('```')
        md.append('')

    if gd:
        md.append('## Gameplay Context (`<GameData>`)')
        for k in sorted(gd.keys()):
            md.append(f'- **{k}**: `{gd[k]}`')
        md.append('')

    md.append('## Resolved CallStack')
    md.append('```text')
    md.extend(resolved_frames if resolved_frames else ['<no PCallStack recorded>'])
    md.append('```')
    md.append('')

    if gpu_lines:
        md.append('## Critical / GPU / DRED Log Lines')
        md.append('```text')
        md.extend(gpu_lines)
        md.append('```')
        md.append('')

    if log_tail:
        md.append(f'## Pre-Crash Log Tail (last {len(log_tail)} lines; {suppressed} repetitive lines collapsed)')
        md.append('```text')
        md.extend(log_tail)
        md.append('```')
        md.append('')

    if summary_text:
        md.append('## Attached Runtime CrashSummary')
        md.append('```text')
        md.append(summary_text.strip())
        md.append('```')
        md.append('')

    report_str = '\n'.join(md)
    report_path = None
    if write_report:
        report_path = out_file if out_file else (crash_dir / 'DiagnosticReport.md')
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report_str, encoding='utf-8')

    return {
        'crashDir': str(crash_dir),
        'crashType': xml_info.get('CrashType', 'Unknown'),
        'isEnsure': xml_info.get('IsEnsure', 'false').lower() == 'true',
        'qaLabel': qa_label,
        'errorMessage': err_msg.splitlines()[0] if err_msg else '',
        'pdbPath': str(pdb_path) if pdb_path else '',
        'pdbReason': pdb_reason,
        'topFrames': resolved_frames[:8],
        'gameData': gd,
        'reportPath': str(report_path) if report_path else '',
        'reportMarkdown': report_str,
    }


def discover_crash_dirs(target: Path, include_ensures: bool) -> list[Path]:
    if (target / 'CrashContext.runtime-xml').is_file() or (target / 'UEMinidump.dmp').is_file():
        return [target]
    if not target.is_dir():
        return []
    dirs = [
        p for p in target.iterdir()
        if p.is_dir() and ((p / 'CrashContext.runtime-xml').is_file() or (p / 'UEMinidump.dmp').is_file())
    ]
    dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    if not include_ensures:
        non_ensure = []
        for d in dirs:
            info = parse_crash_xml(d / 'CrashContext.runtime-xml')
            if info.get('IsEnsure', 'false').lower() != 'true':
                non_ensure.append(d)
        if non_ensure:
            return non_ensure
    return dirs


def main() -> int:
    ap = argparse.ArgumentParser(description='Inspect and symbolize FPSGAME packaged crashes.')
    ap.add_argument('--crash-dir', required=True, help='Specific crash folder or Saved/Crashes directory.')
    ap.add_argument('--qa-root', default=r'F:\FPSGAMEData\Builds\QA')
    ap.add_argument('--archive-root', default=r'Y:\备份\FPSGAME_QA_History')
    ap.add_argument('--project-root', default=str(Path(__file__).resolve().parents[3]))
    ap.add_argument('--engine-root', default=r'E:\Program Files (x86)\UE_5.8')
    ap.add_argument('--pdb', default=None, help='Optional explicit FPSGAME.pdb override.')
    ap.add_argument('--all', action='store_true', help='Inspect all discovered crash directories instead of latest only.')
    ap.add_argument('--include-ensures', action='store_true', help='Include non-fatal Ensure folders.')
    ap.add_argument('--no-write', action='store_true', help='Do not write DiagnosticReport.md into crash folders.')
    ap.add_argument('--out-file', default=None, help='Optional output Markdown path (single crash mode).')
    opts = ap.parse_args()

    target = Path(opts.crash_dir)
    dirs = discover_crash_dirs(target, opts.include_ensures)
    if not dirs:
        print(f'No crash directories found under: {target}')
        return 1

    selected = dirs if opts.all else dirs[:1]
    for d in selected:
        out = Path(opts.out_file) if (opts.out_file and len(selected) == 1) else None
        res = inspect_one_crash(
            d,
            Path(opts.qa_root),
            Path(opts.archive_root),
            Path(opts.project_root),
            Path(opts.engine_root),
            opts.pdb,
            not opts.no_write,
            out,
        )
        print('=' * 72)
        print(f'Crash     : {Path(res["crashDir"]).name} ({res["crashType"]})')
        print(f'QA Build  : {res["qaLabel"] or "Unknown"}')
        print(f'Error     : {res["errorMessage"]}')
        print(f'PDB       : {res["pdbPath"] or "NONE"}  [{res["pdbReason"]}]')
        if res['gameData']:
            summary_gd = ', '.join(f'{k.replace("FPSGAME.","")}={v}' for k, v in sorted(res['gameData'].items()))
            print(f'Context   : {summary_gd}')
        print('Top Stack :')
        for f in res['topFrames']:
            print('  ' + f)
        if res['reportPath']:
            print(f'Report    : {res["reportPath"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
