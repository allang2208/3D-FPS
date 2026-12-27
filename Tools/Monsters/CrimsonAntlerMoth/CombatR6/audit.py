"""Extract the geometry produced by the gameplay brush on compressed UE poses.
The diagnostic never opens a player save, renders a map or writes a game asset."""
from pathlib import Path
import os,json,sys,struct,array
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from shots import moves,eye
work=Path(os.environ['MOTH_REVIEW_WORK'])
data=json.loads((work/'ue.json').read_bytes())
anchors=['thorax','head','antenna_l_02','antenna_r_02','wing_l_04','wing_r_04','leg_fore_l_03','leg_fore_r_03']
ids=[data['bones'].index(n) for n in anchors]
assert u.load_asset('/Game/Monsters/CrimsonAntlerMoth/VFX/M_Moth_Filament_R6')
for key,clip,action,count,_ in moves:
    raw=data['clips'][clip]
    for wide in (0,1):
        total=0
        with (work/(key+str(wide)+'.bin')).open('wb') as out:
            for i in range(count+1):
                row=raw[min(len(raw)-1,i)]
                pts=[u.Vector(row[j][0],row[j][1],row[j][2]-31.9) for j in ids]
                values=u.MothFilament.preview_quads(action,i/60,pts,u.Vector(*eye(key,i/60,wide)))
                assert len(values)%36==0
                total+=len(values)
                out.write(struct.pack('<I',len(values)))
                out.write(array.array('f',values).tobytes())
        assert total>0
        u.log('MOTH_R6_QUADS '+key+' '+str(wide)+' '+str(total//36))
ok=u.CrimsonAntlerMoth.run_headless_gameplay_audit()
u.log(f'[MOTH-AUDIT] PYTHON_RETURN={ok}')
if not ok:raise RuntimeError('Moth combat test failed')
