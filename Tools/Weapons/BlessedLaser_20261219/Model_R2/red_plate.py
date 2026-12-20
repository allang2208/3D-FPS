"""Re-letter the existing red high mesh in place in a new batch. Keep every original word and serial."""
from pathlib import Path
import bpy,sys,math,json,re,shutil,numpy as np,ast
from mathutils import Matrix,Vector
dst,work=[Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:][:2]]
red=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
base=dst.parent/'Model_R5'/'BakeSource'
if not base.is_dir():base=work.parent/'Model_R3'
bpy.ops.wm.open_mainfile(filepath=str(base/'RL01_High_R3.blend'),load_ui=False,use_scripts=False)
bpy.context.preferences.filepaths.save_version=0
# Share the exact polygon alphabet used in the selected B option.
src=(Path(__file__).resolve().parent.parent/'nameplate.py').read_text(encoding='utf-8-sig')
alphabet=dict(zip('BL-01',ast.literal_eval(src[src.index('outlines=')+9:src.index('def industrial')].strip())))
alphabet.update({
'R':[[(0,0),(.29,0),(.29,.552),(.5,.552),(.756,0),(1.078,0),(.795,.598),(1.009,.792),(1.009,1.257),(.806,1.45),(0,1.45)],
[(.29,.802),(.639,.802),(.722,.88),(.722,1.124),(.649,1.193),(.29,1.193)]],
'9':[[(.067,0),(.838,0),(1.035,.19),(1.035,1.26),(.846,1.45),(.197,1.45),(0,1.25),(0,.733),(.191,.547),(.75,.547),(.75,.337),(.672,.26),(.067,.26)],[(.288,.882),(.371,.802),(.75,.802),(.75,1.109),(.668,1.194),(.366,1.194),(.288,1.12)]],
'/':[[(0,0),(.254,0),(.791,1.45),(.535,1.45)]],
'A':[[(0,0),(.301,0),(.387,.291),(.826,.291),(.915,0),(1.211,0),(.763,1.45),(.449,1.45)],[(.465,.546),(.604,1.05),(.748,.546)]],
'E':[[(0,0),(.937,0),(.937,.257),(.299,.257),(.299,.602),(.801,.602),(.801,.862),(.299,.862),(.299,1.193),(.937,1.193),(.937,1.45),(0,1.45)]],
'D':[[(0,0),(.799,0),(1.06,.253),(1.06,1.207),(.799,1.45),(0,1.45)],[(.294,.261),(.677,.261),(.762,.34),(.762,1.114),(.677,1.193),(.294,1.193)]],
'•':[[(.152+.149*math.cos(i*math.tau/16),.725+.149*math.sin(i*math.tau/16)) for i in range(16)]]
})
def glyph(old,word,y,h,width,center,z,other=False):
    cv=bpy.data.curves.new('Stencil • '+word,'CURVE');cv.dimensions='2D';cv.fill_mode='BOTH';cv.extrude=.003
    scale=h/1.45
    widths=[max(v[0] for loop in alphabet[ch] for v in loop)*scale for ch in word]
    spacing=(width-sum(widths))/(len(widths)-1);x=-width*.5
    for ch,w in zip(word,widths):
        for poly in alphabet[ch]:
            curve=cv.splines.new('POLY');curve.points.add(len(poly)-1)
            for p,(xx,zz) in zip(curve.points,poly):
                p.co=(x+xx*scale,(zz-.725)*scale,0,1)
            curve.use_cyclic_u=True
        x+=w+spacing
    cv.materials.append(old.active_material)
    ob=bpy.data.objects.new('New letter',cv);old.users_collection[0].objects.link(ob)
    ob.matrix_world=Matrix.Translation((center,y,z))@Matrix.Rotation(math.pi if other else 0.,4,'Z')@Matrix.Rotation(math.pi/2,4,'X')
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.object.convert(target='MESH')
    label=old.name
    bpy.data.objects.remove(old,do_unlink=True);ob.name=label
    ob['typeface']='BL-01 / B, custom cut stencil'
for obj in list(bpy.context.scene.objects):
    if obj.name=='Etch • RL-01':
        glyph(obj,'RL-01',-14.121,3.37,13.58,2.967,1.92)
    elif obj.name.startswith('Etch • RL-01 '):
        glyph(obj,'RL-01/RED',14.12,1.97,19.46,5.21,1.60,True)
    elif obj.name.startswith('Etch • •  0 1 9'):
        glyph(obj,'•019/A•',-10.047,1.59,14.7,0,-18.763)
    elif obj.name=='Etch • A019':
        glyph(obj,'A019',-14.122,1.10,3.96,15.5,-.19)
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'RL01_High_R5.blend'),relative_remap=False,compress=True)
# Same high transfer inputs and same game UV islands as R3.
lib=(red/'model.py').read_text(encoding='utf-8-sig')
tmp=work
exec(compile(lib[lib.index('def stem(o)'):lib.index('# Reuse procedural')],str(red/'model.py'),'exec'))
for item in ('low.json','low.npz','mikk.npz','uv.npy','density.json','fitted.json'):
    shutil.copyfile(base/item,work/item)
