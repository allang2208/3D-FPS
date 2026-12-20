"""Build editable PBR parts and distance meshes from BL-01; no game assets are touched."""
from pathlib import Path
import sys
rl=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
sys.path.insert(0,str(rl))
sys.dont_write_bytecode=True
common=(rl/'deliver.py').read_text(encoding='utf-8-sig')
pre=common[:common.index('\nreset()\n')]
pre=pre.replace("variants=info('fitted');","").replace("rev=os.environ.get('RL01_BUILD','R2')","rev='R2'")
pre=pre.replace('RL01','BL01').replace('RL-01','BL-01').replace('=14\n','=22\n').replace('43.7','42.43')
exec(compile(pre,str(rl/'deliver.py'),'exec'))
reset()
from detail_lods import profiles
# The chased rays use their own projected charts and remain in the body LOD solver.
simplify=[(a,b,c,[] if lathe and lathe[0]==-3 else lathe) for a,b,c,lathe in tags]
lods=profiles(low,simplify,fragment,combine,decimate)
for j,g in enumerate(lods):
    np.savez(tmp/('stock%d.npz'%j),**deco(g,1.0))
print('BL01 tessellations', [len(q['f']) for q in lods],flush=True)
mat=material()
main=group('01    BL-01  |  PBR   •   4K')
folders={i:group(name,main) for i,name in [(2,'A  /  Armour and shoulders'),(3,'B  /  Chased solar medallions'),(4,'C  /  Multicoated amber optic'),(5,'D  /  Tactile controls'),(6,'E  /  Clamping base')]}
for i,(label,category,flag,shape) in enumerate(tags):
    geo=fragment(low,low['i']==i)
    ob=add(label,part(label,geo),folders[category],mat)
    centre=(geo['p'].min(0)+geo['p'].max(0))*.0005
    ob.data.transform(Matrix.Translation(-Vector(centre)))
    ob.location=centre;ob['source_part']=label
marker('SOCKET_Emitter',[-42.43,0,0],main)
marker('SOCKET_AimGuide',[-72.43,0,0],main)
for j,g in enumerate(lods):
    name='SM_BL01_LOD'+str(j)
    col=group(f'0{j+2}    BL-01   |   LOD{j}   •   Combined',hide=True)
    add(name,part(name,g),col,mat)
original=group('05    High   |   Original gold relief and B stencil',hide=True)
with bpy.data.libraries.load(str(dst/'BL01_High.blend'),link=False) as (a,b):
    b.collections=[s for s in a.collections if s[:2] in ('02','03','04','05','06')]
for c in b.collections:
    original.children.link(c)
    for ob in c.objects:ob.matrix_world=Matrix.Diagonal((.001,.001,.001,1))@ob.matrix_world
lighting_view((0,0,-.003),.143,(-.87,-1,.47))
notes(['BL-01  /  R2    •    Industrial B','01     Editable 4K components, in mm. Pressure ribs, counterbores and rays are modelled.',
       '02–04     Select just one LOD for a combined mesh.','05     High relief source. Gold silk is a runtime effect, not part of this rigid mesh.',
       'Use BL01_Fitted.blend and the FBX folder for individual weapon transforms.',
       'Blender normal +Y. UE-ready DX -Y included. Emissive signal normalized to strength 22.'])
scene['Artwork']='BL-01   /   R2  •  B industrial stencil'
scene['Status']='Blender and FBX. No UE import.'
save('BL01_Master.blend')
(tmp/'base.json').write_text(json.dumps({'high_body_triangles':len(read('high')['f']),'body_triangles':[len(g['f']) for g in lods],'bake':dens},indent=2))
