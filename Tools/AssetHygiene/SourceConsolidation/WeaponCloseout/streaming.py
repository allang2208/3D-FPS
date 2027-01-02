"""Bound memory during concurrent production. Same ZIP64 format and identity checks as Round 8."""
import ctypes, time,types
from pathlib import Path
import r8
class Memory(ctypes.Structure):
    _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong)for n in ['total','free','commit_total','commit_free','virtual','available','extended']]
def room(limit=1536):
    while True:
        s=Memory();s.length=ctypes.sizeof(s)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):raise OSError('Memory status unavailable')
        if s.commit_free>=limit<<20:return
        print('Waiting for available committed memory',s.commit_free>>20,flush=True)
        time.sleep(20)
def save(g,stem,src):
    room()
    path=Path(r8.__file__)
    entry=path.read_text(encoding='utf-8-sig').split('def archive(g,stem,sources):',1)[1].split("if __name__==",1)[0]
    entry=entry.replace("4<<20","256<<10").replace("reading back from Y","reading back from F handoff")
    scope=vars(r8).copy()
    exec(compile('def archive(g,stem,sources):'+entry,str(path), 'exec'),scope)
    scope['archive'](g,stem,src)
