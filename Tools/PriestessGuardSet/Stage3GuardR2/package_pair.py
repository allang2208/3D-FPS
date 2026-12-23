"""Package just the revised pair. CPython builds bounds. Blender -- studio saves the rig and view file."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Stage3Halberd'))
import paths_pg as pg
pg.RUN='Stage3GuardR3' if '--mixed-grip' in sys.argv else 'Stage3GuardR2'
if '--selected-elbows' in sys.argv:
    pg.RUN='Stage3GuardR4'
    if 'drafts' in sys.argv:raise ValueError('R4 is the selected pair')
pg.FRAMES={name:pg.FRAMES[name] for name in ('Idle','Stun')}
pg.LOOPS=tuple(pg.FRAMES)
states=any(flag in sys.argv for flag in ('--states-r5','--sprint-r6','--jason-r7','--attacks'))
if states:
    pg.RUN='Stage3GuardR6' if '--sprint-r6' in sys.argv else 'Stage3GuardR5'
    if '--jason-r7' in sys.argv:pg.RUN='Stage3GuardR7'
    if '--attacks' in sys.argv:pg.RUN='Stage4Attacks'
    if '--attacks' in sys.argv and '--power-r2' in sys.argv:pg.RUN='Stage4AttacksR2'
    if '--attacks' in sys.argv and '--motion-r3' in sys.argv:pg.RUN='Stage4AttacksR3'
    if '--attacks' in sys.argv and '--front-r4' in sys.argv:pg.RUN='Stage4AttacksR4'
    if '--attacks' in sys.argv and '--low-r5' in sys.argv:pg.RUN='Stage4AttacksR5'
    if '--attacks' in sys.argv and '--wind-r6' in sys.argv:pg.RUN='Stage4AttacksR6'
    if '--attacks' in sys.argv and '--advance-r7' in sys.argv:pg.RUN='Stage4AttacksR7'
    if '--attacks' in sys.argv and '--shoulder-r8' in sys.argv:pg.RUN='Stage4AttacksR8'
    if '--attacks' in sys.argv and '--recover-r9' in sys.argv:pg.RUN='Stage4AttacksR9'
    release=pg.json.loads((pg.SOURCE/pg.RUN/'States.json').read_bytes())
    pg.FRAMES=release['frames']
    pg.LOOPS=tuple(release['loops'])
pg.OUT=pg.SOURCE/pg.RUN
pg.RECEIPTS=pg.PROD/pg.KEY/pg.RUN
pg.WORK=pg.ROOT/'Work'/pg.KEY/pg.RUN
pg.ANIM=pg.OUT/'Anim60'
pg.ARMED=pg.OUT/'PriestessGuard_CombatPair.blend'
if states:
    release_suffix='Attacks' if pg.RUN=='Stage4Attacks' else pg.RUN[-2:]
    if pg.RUN=='Stage4AttacksR2':release_suffix='Attacks_R2'
    if pg.RUN=='Stage4AttacksR3':release_suffix='Attacks_R3'
    if pg.RUN=='Stage4AttacksR4':release_suffix='Attacks_R4'
    if pg.RUN=='Stage4AttacksR5':release_suffix='Attacks_R5'
    if pg.RUN=='Stage4AttacksR6':release_suffix='Attacks_R6'
    if pg.RUN=='Stage4AttacksR7':release_suffix='Attacks_R7'
    if pg.RUN=='Stage4AttacksR8':release_suffix='Attacks_R8'
    if pg.RUN=='Stage4AttacksR9':release_suffix='Attacks_R9'
    pg.ARMED=pg.OUT/('PriestessGuard_'+release_suffix+'.blend')
pg.WEAPON=pg.OUT/'Halberd'
if 'bpy' not in sys.modules and '--studio' not in sys.argv and 'studio' not in sys.argv:
    import bounds
else:
    import bpy
    drafts='drafts' in sys.argv
    if drafts:
        pg.FRAMES={f'{k}_{i:02d}':n for k,n in pg.FRAMES.items() for i in range(1,5)}
        pg.LOOPS=tuple(pg.FRAMES)
        pg.ANIM=pg.OUT/'Colab/Drafts60'
    import workshop as shop
    import numpy as np
    def weights(obj,data,start):
        count=len(obj.data.vertices)
        pos=np.array(data['positions'][start:start+count])/pg.CS
        obj.data.vertices.foreach_set('co',pos.astype('f').ravel())
        obj.vertex_groups.clear()
        lookup={}
        for vi,weights in enumerate(data['weights'][start:start+count]):
            for j,w in weights:
                if j not in lookup:lookup[j]=obj.vertex_groups.new(name=data['bones'][j]['name'])
                lookup[j].add([vi],float(w),'REPLACE')
        obj.data.update()

    def prepare(lod,col):
        suf=f'_LOD{lod}' if lod else ''
        data=shop.read(pg.OUT/'Authored'/('Cuirass'+suf+'.json.gz'))
        obj=next(o for o in col.objects if o.name.startswith('SK_PG_Cuirass_Jason'))
        if pg.RUN=='Stage3GuardR4' or states:
            count=sum(n for _,_,n in data['regions'])
            faces=np.asarray(data['triangles'])
            shown=(faces<count).all(1)
            me=bpy.data.meshes.new('PG_Cuirass_ElbowJoint_'+str(lod))
            me.from_pydata((np.asarray(data['positions'][:count])/pg.CS).tolist(),[],faces[shown,::-1].tolist())
            for material in obj.data.materials:me.materials.append(material)
            uv=np.asarray(data['uv'])[shown,::-1]
            uv[...,1]=1.-uv[...,1]
            me.uv_layers.new(name='UVMap').data.foreach_set('uv',uv.astype('f').ravel())
            mat=np.asarray(data['triangle_materials'],'i')[shown]
            me.polygons.foreach_set('material_index',mat)
            me.polygons.foreach_set('use_smooth',np.array([data['keys'][i]!='Glass' for i in mat],bool))
            me.update()
            me.set_sharp_from_angle(angle=1.14)
            obj.data=me
            obj['regions']=pg.json.dumps(data['regions'])
        weights(obj,data,0)
        tri=np.array(data['triangles'])
        visible=(tri<len(obj.data.vertices)).all(1)
        normals=np.array(data['normals'])[visible,::-1]*np.sign(pg.CS)
        obj.data.normals_split_custom_set(normals.reshape(-1,3).tolist())
        obj['registration']=pg.RUN+' / same-side swept leg support'
        if lod==0:
            for o in bpy.data.collections['Simulation_Only'].objects:
                if o.type=='MESH' and len(o.data.vertices)==578:weights(o,data,len(data['positions'])-578)
    if states:
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Stage3GuardR5'))
        import release_tools
        prepare=release_tools.prepare_all(prepare,pg,shop)
    glb='PriestessGuard_'+release_suffix+'.glb' if states else 'PriestessGuard_CombatPair.glb'
    if '--studio-only' not in sys.argv:
        shop.build_character(prepare,None if drafts else glb,
                             display_basis=states or pg.RUN in ('Stage3GuardR3','Stage3GuardR4'))
    if 'studio' in sys.argv:
        import gif_stage
