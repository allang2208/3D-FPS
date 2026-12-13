"""Golden Crystal • V2 design. Blender 5.1 background build, pack and render."""
from pathlib import Path
import argparse
import sys
import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import finishes as f
from sculpt import MAT, layer, gem
from restraints import restraints
from foundation import foundation
from atelier import courtyard, lights, shots


def shaders(source):
    MAT['gem'] = f.citrine(source/'Items/MagicCrystalOre/MagicCrystalOre_Master.blend')
    for key,color,power in [
        ('heart',(1,.625,.082),7.9), ('gold',(1.,.534,.051),5.65),
        ('hair',(1.,.57,.097),2.4), ('pane',(1,.5,.18),2.6),
        ('pane_dim',(1,.47,.146),.85), ('lantern',(1,.57,.178),6.9)]:
        MAT[key] = f.luminous('TE • '+key,color,power)
    MAT['iron'] = f.forge('TE • Forged iron')
    MAT['dark'] = f.forge('TE • Black oxide',dark=.47)
    MAT['bronze'] = f.forge('TE • Worn bronze',True)
    for name,v in [('rock',.57),('rock2',.48),('rock3',.70),('receiver',.55),
                   ('sett',.28),('rain',.18),('wall',.31)]:
        MAT[name] = f.stone('TE • '+name,v,name=='receiver')
    for key,rgb in [('mortar',(.019,.017,.015)),('leather',(.045,.018,.009)),
                    ('moss',(.036,.051,.012)),('tips',(.125,.156,.038)),
                    ('plaster',(.125,.103,.082)),('cavity',(.012,.014,.019)),
                    ('timber',(.033,.017,.008))]:
        MAT[key] = f.base('TE • '+key,rgb,0.,.85)[0]


def engine(sc, samples):
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    sc.cycles.device = 'CPU'
    for t in ('OPTIX','CUDA'):
        try:
            prefs.compute_device_type = t
            prefs.refresh_devices()
            ds = [d for d in prefs.devices if d.type==t]
            if ds:
                for d in prefs.devices:
                    d.use = (d.type==t)
                sc.cycles.device = 'GPU'
                print('TE •',t,ds[0].name,flush=True)
                break
        except (TypeError, RuntimeError):
            continue
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_min_samples = 16
    sc.cycles.adaptive_threshold = .012
    sc.cycles.max_bounces = 16
    sc.cycles.glossy_bounces = 8
    sc.cycles.transmission_bounces = 14
    sc.cycles.diffuse_bounces = 3
    sc.cycles.sample_clamp_indirect = 13.
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = True
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Base Contrast'
    sc.view_settings.exposure = -.39
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.


def frame(sc, shot):
    cam,w,h,name = shot
    sc.camera = cam
    sc.render.resolution_x,sc.render.resolution_y = w,h
    sc.render.filepath = '//' + name + '.png'


def build(options):
    root = Path(options.data).resolve()
    source = root/'ArtProduction/SourceAssets'
    dest = source/'WorldGeneration/TownEnergy'/options.batch
    review = root/'ArtReviews/TownEnergy'/options.batch
    ref = root/'ArtReviews/TownEnergy/20261212-GoldenCrystal-V2'
    dest.mkdir(parents=True,exist_ok=True)
    review.mkdir(parents=True,exist_ok=True)
    master = dest/'GoldenCrystal_Master.blend'
    if master.exists():
        raise FileExistsError(master)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = 'Town Energy • Golden Crystal'
    engine(sc, options.samples)
    shaders(source)
    principal = layer('00 • Town Energy | Golden Crystal')
    stage = layer('90 • Presentation | do not export')
    gem(layer('01 • Cut quartz',principal),layer('02 • Luminescent veins',principal))
    print('TE • Faceted crystal and inclusions',flush=True)
    restraints(principal)
    print('TE • Cross chains, shoes, four tethers and anchor pins',flush=True)
    foundation(principal)
    print('TE • Masonry and inlay',flush=True)
    courtyard(stage)
    lights(stage,sc)
    views = shots(stage)
    frame(sc,views[0])
    root_obj = bpy.data.objects.new('Golden Crystal  |  SCALE',None)
    principal.objects.link(root_obj)
    root_obj.empty_display_type = 'CIRCLE'
    root_obj.empty_display_size = 2.015
    root_obj['dimensions_m'] = 'H3.00 x corner diameter 1.00 | base D4.00 H0.24 | gap 0.45'
    root_obj['design'] = 'TownEnergy / 20261212-GoldenCrystal-V2'
    for ob in list(principal.all_objects):
        if ob!=root_obj:
            ob.parent = root_obj
    for name in ['GoldenCrystal_Town.png','GoldenCrystal_Views.png']:
        refimg = bpy.data.images.load(str(ref/name))
        refimg.use_fake_user = True
        refimg.pack()
        refimg.filepath = '//'+name
    for script in ('build.py','sculpt.py','finishes.py','foundation.py','restraints.py','atelier.py'):
        txt = bpy.data.texts.new('Source • '+script)
        txt.write((HERE/script).read_text(encoding='utf-8'))
        txt.use_fake_user = True
    note = bpy.data.texts.new('00 • 编辑说明')
    note.write('以米为单位。选中 Golden Crystal | SCALE 等比缩放。00 组为模型，90 组为渲染布景。\n'
               '晶体、内纹、缠链、四组牵引链、锚座、石板、铜嵌条可单独编辑。中央圆石的局部聚光纹在 receiver 材质中。\n'
               '已内嵌 V2 两张参考图与制作脚本。01、02、03、04 号相机依次为主图、俯视、交叉链与地环。')
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space = area.spaces.active
                space.region_3d.view_perspective = 'CAMERA'
                space.overlay.show_overlays = False
                space.shading.color_type = 'MATERIAL'
                space.shading.show_cavity = True
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(master), compress=True, relative_remap=False)
    print('TE • Saved',master,flush=True)
    for shot in views:
        frame(sc,shot)
        path = review/(shot[-1]+'.png')
        if path.exists():
            raise FileExistsError(path)
        sc.render.filepath = str(path)
        print('TE • Render',path,flush=True)
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--data',required=True)
    p.add_argument('--batch',required=True)
    p.add_argument('--samples',type=int,default=128)
    build(p.parse_args(sys.argv[sys.argv.index('--')+1:]))
