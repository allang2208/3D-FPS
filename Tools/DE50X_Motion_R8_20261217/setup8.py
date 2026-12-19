from pathlib import Path
import sys
here=Path(__file__).resolve().parent
prev7=here.parent/'DE50X_Set_R7_20261217'
w7=here.parents[1]/'Work'/prev7.name
sys.path.insert(0,str(prev7))
def load7(fname,ns,edits=()):
    original=prev7/fname
    source=original.read_text(encoding='utf8')
    for a,b in edits:
        if a not in source:raise ValueError(a)
        source=source.replace(a,b)
    exec(compile(source,str(original),'exec'),ns)
