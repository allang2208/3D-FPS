"""Editable, render-only courtyard flats, reflection lights and cameras."""
from math import radians
import bpy
from pathlib import Path
from sculpt import (V, Z, X, Y, ZERO, unit, tau, sin, cos, pi, rng, MID, TOP,
                    mesh, block, layer, bolt, filament, MAT)
import finishes


def courtyard(stage):
    c = layer('91 • Foreground cobbles',stage)
    block(c,'Courtyard bedding',-Z*.081,(30,32,.10),'mortar')
    for j in range(-12,22):
        y = j*.335
        for k in range(-14,15):
            x = (k+(j%2)*.5)*.463
            if x*x+y*y<1.64**2:
                continue
            dims = (.451+rng.uniform(-.004,.006), .326, .074+rng.uniform(-.012,.007))
            block(c,'Old setts',V((x,y,-.042)),dims,rng.choice(('sett','sett','rain')),
                  rng.uniform(.012,.024),rng.uniform(-.011,.011),rng.uniform(.012,.044))
    block(c,'Far paving',V((0,10,-.054)),(32,10,.084),'sett',.01)
    # A shallow scenic flat behind the asset. Dark recessed arcade, lit windows and oak.
    c = layer('92 • Arcade backdrop',stage)
    block(c,'Recesses',V((0,11.35,3)),(31,.35,8),'cavity')
    for i in range(-4,5):
        x = 2.85*i
        for row in range(6):
            block(c,'Arcade pillar',V((x,9.86,.177+.356*row)),(.61,.89,.35),
                  rng.choice(('wall','sett')),.022,0,.04)
        for height in (.19,1.995,2.14):
            block(c,'Cornice',V((x,9.84,height)),(.78,1.05,.12),'wall',.014)
        cen = V((x+1.425,9.93,2.14))
        for j in range(15):
            verts = []
            for y in (-.45,.45):
                for ang,rad in ((pi*j/15+.004,1.075),(pi*j/15+.004,1.409),
                                (pi*(j+1)/15-.004,1.409),(pi*(j+1)/15-.004,1.075)):
                    verts.append(cen+V((rad*cos(ang),y,rad*sin(ang))))
            mesh(c,'Voussoir',verts,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),
                                      (2,6,7,3),(3,7,4,0)],'wall',.012)
        block(c,'Upper plaster',V((x,9.92,5.46)),(2.85,.76,4.35),'plaster')
        block(c,'Stud',V((x,9.482,5.45)),(.21,.208,4.56),'timber',.009)
        for z in (3.47,3.81,5.75):
            block(c,'Floor beam',V((x,9.408,z)),(2.85,.24,.186),'timber',.007)
        wx = x + 1.42
        block(c,'Recess',V((wx,9.489,4.825)),(1.29,.26,1.67),'timber',.018)
        for k in range(3):
            for l in range(5):
                block(c,'Leaded pane',V((wx+(k-1)*.355,9.35,4.83+(l-2)*.284)),(.31,.037,.248),
                      rng.choice(('pane','pane_dim','pane_dim','cavity')),.005)
        for h in (4.03,5.62):
            block(c,'Sill',V((wx,9.29,h)),(1.48,.45,.14),'timber',.012)
        if i in (-2,-1,1,2):
            p = V((x,9.15,1.65))
            block(c,'Glazed lantern',p,(.21,.19,.39),'lantern',.008)
            for d in [-1,1]:
                block(c,'Lantern cap',p+Z*d*.22,(.305,.289,.06),'dark',.018)
                for s in [-1,1]:
                    block(c,'Rib',p+X*.104*s+Y*.093*d,(.022,.022,.425),'iron')
            lamp(c,'Lantern pool','POINT',p-Y*.27,(1,.42,.114),56,.28)
        # Deep oak doors sit behind the arcade. Backlit glass over the lintel.
        for j in range(13):
            dx = (j-6)*.161
            h = 2.12+max(0,1.04**2-dx*dx)**.5
            block(c,'Plank',V((wx+dx,10.71,h/2)),(.155,.108,h),'timber',.007)
        for z in (.26,1.46,2.10):
            block(c,'Strap',V((wx,10.643,z)),(2.05,.05,.089),'dark',.008)
        if i in (-2,1):
            for j in range(11):
                a = .205+j*.272
                p = V((wx+.73*cos(a),10.622,2.14+.73*sin(a)))
                bolt(c,'Transom',p,Y,.066,.038,'pane_dim',8)
            lamp(c,'Reflected light','POINT',V((wx,10.12,2.4)),(1,.41,.105),21,.39)
        for z in (.245,1.49,2.14):
            for side in (-1,1):
                bolt(c,'Hardware',V((wx+side*.61,10.608,z)),Y,.046,.06,'bronze',8)


def lamp(c, name, kind, p, color, power, size, target=ZERO, tall=0.):
    data = bpy.data.lights.new(name,kind)
    ob = bpy.data.objects.new(name,data)
    c.objects.link(ob)
    data.energy = power
    data.color = color
    ob.location = p
    if kind=='AREA':
        data.shape = 'RECTANGLE' if tall else 'DISK'
        data.size = size
        if tall:
            data.size_y = tall
        ob.rotation_euler = (target-p).to_track_quat('-Z','Y').to_euler()
    else:
        data.shadow_soft_size = size
        ob.visible_glossy = False
        ob.visible_transmission = False
    return ob


def lights(stage, scene):
    c = layer('93 • Dusk and reflection strips',stage)
    env = bpy.data.worlds.new('Twilight • cool courtyard')
    env.use_nodes = True
    scene.world = env
    nt = env.node_tree
    envtex = finishes.node(nt,'TexEnvironment')
    path = Path(bpy.utils.system_resource('DATAFILES'))/'studiolights/world/courtyard.exr'
    if not path.exists():
        path = Path(bpy.app.binary_path).parent/'5.1/datafiles/studiolights/world/courtyard.exr'
    envtex.image = bpy.data.images.load(str(path))
    envtex.image.pack()
    bg = next(n for n in nt.nodes if n.type=='BACKGROUND')
    finishes.plug(nt,envtex.outputs[0],bg,'Color')
    bg.inputs['Strength'].default_value = .23
    finishes.arrange(nt)
    aim = Z*MID
    lamp(c,'Opening in the clouds','AREA',V((-3.8,-3.9,6.7)),(.77,.85,1),355,3.6,aim)
    lamp(c,'Blue vault','AREA',V((4.8,-.7,4.3)),(.49,.65,1),245,2.5,aim,4.5)
    lamp(c,'Daylight • rim','AREA',V((1.96,3.83,5.82)),(.61,.78,1.),580,3.6,aim,1.65)
    lamp(c,'Amber edge','AREA',V((-2.58,1.28,3.2)),(1.,.7,.32),145,.32,aim,3.65)
    lamp(c,'Front strip','AREA',V((2.3,-3.15,2.71)),(1.,.88,.68),94,.24,aim,2.94)
    lamp(c,'Long glint','AREA',V((-3.6,-1.7,2.9)),(.87,.946,1.),143,.37,aim,4.27)
    rear = lamp(c,'Behind • quartz transmission','AREA',V((-.12,2.25,1.92)),(1.,.725,.215),93,1.45,aim,2.25)
    rear.visible_transmission = False
    rear.visible_glossy = False
    lamp(c,'Pool on receiving stone','POINT',Z*(TOP+.25),(1.,.52,.072),34,.095)


def camera(c, name, target, dist, elevation, azimuth, lens, fstop):
    data = bpy.data.cameras.new(name)
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.lens = lens
    ob = bpy.data.objects.new(name,data)
    c.objects.link(ob)
    ob.location = target + (unit(radians(azimuth)-pi/2)*cos(radians(elevation))+
                            Z*sin(radians(elevation)))*dist
    ob.rotation_euler = (target-ob.location).to_track_quat('-Z','Y').to_euler()
    data.dof.use_dof = True
    data.dof.focus_distance = dist
    data.dof.aperture_fstop = fstop
    data.dof.aperture_blades = 9
    data.clip_start = .04
    data.clip_end = 180
    return ob


def shots(stage):
    c = layer('94 • Camera set',stage)
    return [
        (camera(c,'01 • The heart',Z*1.51,10.5,13.0,5,82,1.78),1728,1920,'01_GoldenCrystal'),
        (camera(c,'02 • Four stations',Z*.675,9.3,61.,10.,68,6.3),1800,1800,'02_Anchors'),
        (camera(c,'03 • Chainwork',V((.046,-.37,MID+.005)),3.22,7.,14.,77,6.3),1920,1280,'03_Chains'),
        (camera(c,'04 • Pin and eye',V((1.15,-1.15,.394)),2.29,22.,13.,81,7.1),1620,1080,'04_Mooring')
    ]
