"""Use the installed project decoder, redirecting its temporary files to this study."""
import json,os,sys
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parents[2]
job=base/'Work/PKM_ReloadStudy_20261228'
tool=base/'Tools/PKM_MW19_GMod_20261220/ingest.py'
src=tool.read_text(encoding='utf-8-sig').replace('WORK = PROJECT / "Work" / HERE.name','WORK = REVIEW / "ref"')
ns={'__name__':'pkm_reference','__file__':str(tool),'REVIEW':job}
exec(compile(src,str(tool),'exec'),ns)
ns['decode_mdl']()
