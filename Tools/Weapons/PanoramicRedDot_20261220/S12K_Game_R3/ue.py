from pathlib import Path
import os,json,sys,unreal as u
sys.dont_write_bytecode=True
Y=Path(os.environ['RD_JOB'])
X=Path(__file__).resolve().parent
sys.path.insert(0,str(X))
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(Y/'Host').resolve():raise RuntimeError('Private host required')
import mesh_io as io
seed=json.loads((Y/'seed.json').read_text('utf8'))
def extract():
    result={}
    for key in ('seat','optic'):
        o=u.load_asset(seed[key])
        result[key]=dict(tris=io.write(io.read(o),Y/(key+'.raw')),slots=[(str(m.material_slot_name),m.material_interface.get_path_name()) for m in o.get_editor_property('static_materials')],sockets={})
        for n in seed['spec']['sockets_ue_cm']:
            s=o.find_socket(n)
            if s:result[key]['sockets'][n]=str(s.get_editor_property('relative_location'))
    (Y/'original.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    u.log('RD01 source frames acquired')
if os.environ['RD_STEP']=='extract':extract()
else:
    import rd_build
    rd_build.run(seed,X,Y)
