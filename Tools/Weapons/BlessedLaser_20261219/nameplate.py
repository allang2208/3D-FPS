"""Revise only the existing BL-01 plaque. Uses the saved R1 scene and actual game UI face.
Blender --background --python nameplate.py -- <source batch> <work> [optional camera list]
"""
from pathlib import Path
import bpy,sys, math
from mathutils import Vector,Matrix
args=sys.argv[sys.argv.index('--')+1:]
dst,work=[Path(v).resolve() for v in args[:2]]
root=Path(__file__).resolve().parents[3]
ui_face=root/'Content/UI/GunsmithWorkbench/Fonts/NotoSansSC-Bold.otf'
base=dst.parent/'Concept_R1'/'BL01_Concept.blend'
bpy.ops.wm.open_mainfile(filepath=str(base),load_ui=False,use_scripts=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
devices=prefs.get_devices_for_type('OPTIX')
if any(d.type=='OPTIX' for d in devices):
    for d in devices:d.use=d.type=='OPTIX'
    sc.cycles.device='GPU'
old=bpy.data.objects['Etch • B L - 0 1']
collection=old.users_collection[0]
mat=old.active_material
anchor=Vector((6.39,old.location.y,-23.68))
rot=Matrix.Rotation(math.pi/2,4,'X')
font=bpy.data.fonts.load(str(ui_face))
def ui(ch):
    c=bpy.data.curves.new('Gunsmith UI • '+ch,'FONT')
    c.font=font;c.body=ch;c.size=10;c.extrude=.00001;c.resolution_u=18
    c.align_x='LEFT';c.align_y='TOP_BASELINE'
    ob=bpy.data.objects.new('UI outline '+ch,c);collection.objects.link(ob)
    return ob

# Alternative: drawn catalogue lettering, clipped corners, open stencil bridges on B and 0.
outlines=[
    [[(0,0),(.814,0),(1.01,.174),(1.01,.607),(.852,.748),(1,.892),(1,1.27),(.804,1.45),(0,1.45)],
    [(.277,.255),(.654,.255),(.727,.319),(.727,.543),(.646,.614),(.277,.614)],
    [(.277,.855),(.642,.855),(.717,.92),(.717,1.13),(.64,1.195),(.277,1.195)]],
    [[(0,0),(.925,0),(.925,.262),(.292,.262),(.292,1.45),(0,1.45)]],
    [[(0,.592),(.72,.592),(.72,.858),(0,.858)]],
    [[(0,.204),(.197,0),(.459,0),(.459,.255),(.349,.255),(.287,.319),(.287,1.13),(.349,1.195),(.459,1.195),(.459,1.45),(.197,1.45),(0,1.246)],
     [(1.05,.204),(.853,0),(.591,0),(.591,.255),(.701,.255),(.763,.319),(.763,1.13),(.701,1.195),(.591,1.195),(.591,1.45),(.853,1.45),(1.05,1.246)]],
    [[(0,.943),(.337,1.134),(.337,0),(.643,0),(.643,1.45),(.343,1.45),(0,1.246)]]]
def industrial(i):
    c=bpy.data.curves.new('Faceted outline','CURVE')
    c.dimensions='2D';c.fill_mode='BOTH';c.extrude=.0001
    for loop in outlines[i]:
        spline=c.splines.new('POLY');spline.points.add(len(loop)-1)
        for a,(x,y) in zip(spline.points,loop):a.co=(x,y,0,1)
        spline.use_cyclic_u=True
    ob=bpy.data.objects.new('Machined mark',c);collection.objects.link(ob)
    return ob
def outline(use_ui):
    pieces=[]
    for i,ch in enumerate('BL-01'):
        o=ui(ch) if use_ui else industrial(i)
        bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
        bpy.ops.object.convert(target='MESH')
        vertices=o.data.vertices
        xx=[v.co.x for v in vertices];yy=[v.co.y for v in vertices]
        pieces.append((o,min(xx),max(xx)-min(xx),min(yy),max(yy)-min(yy)))
    # Treat 0's optical overshoot as part of the font, preserve native proportions.
    scale=1.81/pieces[0][4]
    widths=[p[2]*scale for p in pieces]
    gap=(9.0-sum(widths))/4
    x=-4.50
    for i,(o,lo,w,y,h) in enumerate(pieces):
        for v in o.data.vertices:
            a,b,z=v.co
            v.co=((a-lo)*scale+x,(b-y-h/2)*scale,.003 if z>0 else -.003)
        x+=widths[i]+gap
        o.data.update()
    bpy.ops.object.select_all(action='DESELECT')
    for o,*_ in pieces:o.select_set(True)
    glyph=pieces[0][0]
    bpy.context.view_layer.objects.active=glyph
    bpy.ops.object.join()
    glyph.data.materials.clear();glyph.data.materials.append(mat)
    glyph.matrix_world=Matrix.Translation(anchor)@rot
    glyph.name='BL-01  /  Noto Sans SC Bold' if use_ui else 'BL-01  /  Faceted stencil'
    glyph.data.name=glyph.name
    glyph['font_source']=ui_face.relative_to(root).as_posix() if use_ui else 'Original polygon lettering • nameplate.py'
    glyph['inscription']='BL-01'
    return glyph
a=outline(True);b=outline(False)
if not font.users:bpy.data.fonts.remove(font)
def show(which):
    for o in (a,b):
        o.hide_render=o!=which
        o.hide_viewport=o!=which
    bpy.context.view_layer.update()
hero=sc.camera
floor=bpy.data.objects['Studio sweep']
silk=next(c for c in sc.collection.children if c.name.startswith('07 '))
def cam(idx):
    return next(o for o in sc.objects if o.type=='CAMERA' and o.name.startswith(idx+' '))
close=bpy.data.objects.new('09   /   Serial detail',bpy.data.cameras.new('Serial detail'))
sc.collection.objects.link(close);close.data.type='ORTHO';close.data.ortho_scale=26.2
close.data.clip_start=.2;close.data.clip_end=2000
close.location=anchor+Vector((-.41,-1,.247)).normalized()*153
close.rotation_euler=(anchor-close.location).to_track_quat('-Z','Y').to_euler()
def shoot(key,object,angle,width,height):
    if args[2:] and key not in args[2:]:return
    show(object)
    ishero=angle==hero
    sc.camera=angle;sc.render.resolution_x=width;sc.render.resolution_y=height
    sc.render.use_compositing=ishero;sc.render.film_transparent=not ishero
    sc.cycles.samples=56 if ishero else 38
    floor.hide_render=not ishero;silk.hide_render=not ishero
    sc.render.filepath=str(work/(key+'.png'))
    print('PLATE',key,flush=True)
    bpy.ops.render.render(write_still=True)
# Preserve R1 untouched. Use native lettering outlines so opening the design needs no font installation.
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=None
bpy.data.objects.remove(old,do_unlink=True)
show(a)
sc['Inscription']='BL-01 / UI Bold. To switch, hide the active label and enable the stencil label, both in collection 06.'
sc.render.filepath='//BL01_UI.png'
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'BL01_Concept.blend'),relative_remap=False,compress=True)
shoot('plate_ui',a,close,2048,832)
shoot('plate_stencil',b,close,2048,832)
shoot('hero',a,hero,3200,2200)
shoot('side',a,cam('03'),2304,1368)
shoot('clear',a,cam('02'),2560,1920)
shoot('rear',a,cam('06'),1880,1410)
shoot('hero_stencil',b,hero,3200,2200)
