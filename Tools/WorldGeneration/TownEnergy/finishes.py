"""Town Energy. Meter-scale quartz, weathered basalt and forged metal finishes."""
import bpy


def node(nt, kind, **values):
    n = nt.nodes.new('ShaderNode' + kind)
    for name, value in values.items():
        n.inputs[name].default_value = value
    return n


def plug(nt, source, target, key):
    nt.links.new(source, target.inputs[key])


def ramp(nt, source, pairs):
    r = node(nt, 'ValToRGB')
    stops = r.color_ramp.elements
    stops.remove(stops[1])
    for i, (x, color) in enumerate(pairs):
        s = stops.new(x) if i else stops[0]
        s.position = x
        s.color = (*color, 1)
    plug(nt, source, r, 0)
    return r.outputs[0]


def mix(nt, a, b, fac, mode='MIX'):
    m = node(nt, 'MixRGB')
    m.blend_type = mode
    for i, k in enumerate((fac, a, b)):
        if isinstance(k, (int, float, tuple)):
            m.inputs[i].default_value = k
        else:
            plug(nt, k, m, i)
    return m.outputs[0]


def tex(nt, vec, scale, detail=5, distortion=0.15, rough=.62):
    n = node(nt, 'TexNoise', Scale=scale, Detail=detail, Roughness=rough, Distortion=distortion)
    plug(nt, vec, n, 'Vector')
    return n.outputs['Fac']


def relief(nt, bs, signal, distance, strength, prev=None):
    b = node(nt, 'Bump', Strength=strength, Distance=distance)
    plug(nt, signal, b, 'Height')
    if prev is not None:
        plug(nt, prev, b, 'Normal')
    plug(nt, b.outputs[0], bs, 'Normal')
    return b.outputs[0]


def arrange(nt):
    # Group nodes into columns by distance from the output, including imported nodes.
    depth = {}

    def visit(n, d):
        if depth.get(n, -1) >= d:
            return
        depth[n] = d
        for sock in n.inputs:
            for link in sock.links:
                visit(link.from_node, d + 1)
    for n in nt.nodes:
        if n.type in ('OUTPUT_MATERIAL', 'OUTPUT_WORLD'):
            visit(n, 0)
    y = {}
    for n in nt.nodes:
        col = depth.get(n, -1)
        n.location = (540 - 325 * col, y.get(col, 250))
        y[col] = n.location.y - (950 if n.type == 'BSDF_PRINCIPLED' else
                                 295 + 21 * sum(not i.hide and i.enabled for i in n.inputs))


def base(name, color, metallic=0., rough=.6):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = m.diffuse_color
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Roughness'].default_value = rough
    return m, nt, bs


def luminous(name, color, watts):
    m, nt, bs = base(name, color)
    bs.inputs['Emission Color'].default_value = (*color, 1)
    bs.inputs['Emission Strength'].default_value = watts
    if hasattr(m, 'cycles') and hasattr(m.cycles, 'emission_sampling'):
        m.cycles.emission_sampling = 'NONE'
    return m


def citrine(ore):
    # Append, never link or write the mining source. Retain its Voronoi, pocket,
    # facet, pointiness, grazing color, roughness, emission and micro-normal graph.
    with bpy.data.libraries.load(str(ore), link=False) as (_, data):
        data.materials = ['Mat_MagicCrystalOre_Crystal']
    m = data.materials[0]
    m.name = 'TE • 01   Golden crystal   |   MagicCrystalOre'
    m.diffuse_color = (.95, .46, .055, .76)
    m['derived_from'] = 'Items/MagicCrystalOre/MagicCrystalOre_Master.blend :: Mat_MagicCrystalOre_Crystal'
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    for n in list(nt.nodes):
        if n.type == 'VALTORGB':
            es = n.color_ramp.elements
            if len(es) == 3:
                for e, c in zip(es, [(1, .88, .33), (1, .925, .43), (1, .976, .59)]):
                    e.color = (*c, 1)
            elif n.outputs[0].links and any(l.to_socket == bs.inputs['Roughness'] for l in n.outputs[0].links):
                es[0].color = (.036, .036, .036, 1)
                es[1].color = (.13, .13, .13, 1)
            elif 0 < es[1].position < .09:
                es[1].position = .019
        elif n.type == 'MIX' and n.data_type == 'RGBA':
            if any(l.to_socket == bs.inputs['Emission Color'] for l in n.outputs[2].links):
                n.inputs[6].default_value = (.101, .046, .0018, 1)
                n.inputs[7].default_value = (1., .586, .058, 1)
            else:
                n.inputs[7].default_value = (1., .96, .78, 1)
        elif n.type == 'TEX_VORONOI':
            n.inputs['Scale'].default_value = 2.35 if n.feature == 'DISTANCE_TO_EDGE' else 3.2
        elif n.type == 'TEX_NOISE':
            n.inputs['Scale'].default_value *= .32
        elif n.type == 'BUMP':
            n.inputs['Strength'].default_value = .075
            n.inputs['Distance'].default_value = .00042
    for key, val in {'Transmission Weight': 1., 'IOR': 1.544, 'Metallic': 0.,
                     'Coat Weight': .24, 'Coat Roughness': .054, 'Emission Strength': .79}.items():
        bs.inputs[key].default_value = val
    absorption = node(nt, 'VolumeAbsorption', Color=(1., .818, .015, 1), Density=1.52)
    absorption.label = 'Amber optical depth • per metre'
    plug(nt, absorption.outputs[0], out, 'Volume')
    arrange(nt)
    return m


def forge(name, brass=False, dark=1.):
    tint = (.44, .235, .072) if brass else (.059, .056, .053)
    col = tuple(a * dark for a in tint)
    m, nt, bs = base(name, col, .91, .32)
    v = node(nt, 'TexCoord').outputs['Object']
    forgegrain = tex(nt, v, 46, 5)
    patina = tex(nt, v, 8, 6, .28)
    tool = tex(nt, v, 630, 2)
    oxide = (.055, .085, .061) if brass else (.052, .021, .009)
    coat = ramp(nt, mix(nt, forgegrain, patina, .5),
                [(.26, oxide), (.406, tuple(a * .32 for a in col)), (.54, col),
                 (.76, tuple(a * 1.55 for a in col))])
    point = node(nt, 'NewGeometry').outputs['Pointiness']
    polished = ramp(nt, point, [(.507, (0.,)*3), (.565, (.77,)*3)])
    edge = (.82, .57, .23, 1) if brass else (.167, .145, .121, 1)
    plug(nt, mix(nt, coat, edge, polished), bs, 'Base Color')
    wear = ramp(nt, forgegrain, [(.27, (.68,)*3), (.71, (.273,)*3)])
    plug(nt, mix(nt, wear, (.215,)*3 + (1,), polished), bs, 'Roughness')
    bump = relief(nt, bs, forgegrain, .00115, .44)
    relief(nt, bs, tool, .00022, .39, bump)
    arrange(nt)
    return m


def stone(name, dim=1., pool=False):
    m, nt, bs = base(name, (.125*dim, .126*dim, .135*dim))
    vec = node(nt, 'TexCoord').outputs['Object']
    geo = node(nt, 'NewGeometry')
    large = tex(nt, vec, 2.4, 6, .46)
    medium = tex(nt, vec, 16, 5, .31)
    grit = tex(nt, vec, 145, 4)
    speckle = tex(nt, vec, 492, 2)
    field = mix(nt, mix(nt, large, medium, .47), grit, .35)
    tones = [(.24, (.018, .021, .027)), (.435, (.043, .051, .059)),
             (.51, (.11, .121, .137)), (.574, (.184, .173, .147)), (.68, (.38, .355, .311))]
    granites = ramp(nt, field, [(k, tuple(c * dim for c in v)) for k, v in tones])
    p = ramp(nt, grit, [(.22, (.17,)*3), (.39, (.76,)*3), (.66, (1.,)*3)])
    rock = mix(nt, granites, p, .73, 'MULTIPLY')
    # Irregular scale lichen islands, born in the same local coordinates as the relief.
    lichen = ramp(nt, mix(nt, medium, large, .58), [(.363, (.94,)*3), (.391, (0.,)*3)])
    rock = mix(nt, rock, (.046*dim, .059*dim, .013*dim, 1), lichen)
    mica = ramp(nt, speckle, [(.29, (.18,)*3), (.451, (.67,)*3), (.576, (1.,)*3), (.658, (2.43,)*3)])
    rock = mix(nt, rock, mica, .78, 'MULTIPLY')
    lip = ramp(nt, geo.outputs['Pointiness'], [(.482, (.0,)*3), (.56, (.52,)*3)])
    plug(nt, mix(nt, rock, (.255*dim, .223*dim, .175*dim, 1), lip), bs, 'Base Color')
    plug(nt, ramp(nt, mix(nt, large, grit, .44), [(.32, (.245,)*3), (.61, (.8,)*3)]), bs, 'Roughness')
    n1 = relief(nt, bs, medium, .018, .66)
    n2 = relief(nt, bs, grit, .0023, .54, n1)
    relief(nt, bs, speckle, .00068, .34, n2)
    if pool:
        # Art-directed refracted pool, restricted to the small receiving disk.
        # Kept separate from the gemstone so the source can be used in a gameplay scene.
        caustic(nt, bs, vec, medium)
    arrange(nt)
    return m


def caustic(nt, bs, vec, surface):
    xyz = node(nt, 'VectorMath')
    xyz.operation = 'MULTIPLY'
    plug(nt, vec, xyz, 0)
    xyz.inputs[1].default_value = (1, 1, 0)
    length = node(nt, 'VectorMath')
    length.operation = 'LENGTH'
    plug(nt, xyz.outputs[0], length, 0)
    fade = ramp(nt, length.outputs['Value'], [(.02, (1.,)*3), (.28, (.62,)*3), (.58, (0.,)*3)])
    d = node(nt, 'TexNoise', Scale=4.1, Detail=4., Distortion=.34)
    plug(nt, vec, d, 'Vector')
    lines = node(nt, 'TexVoronoi')
    lines.feature = 'DISTANCE_TO_EDGE'
    lines.inputs['Scale'].default_value = 6.6
    plug(nt, mix(nt, vec, d.outputs['Color'], .24), lines, 'Vector')
    caust = ramp(nt, lines.outputs['Distance'], [(0, (1., .55, .115)), (.039, (.61, .22, .018)),
                                                (.132, (.046, .016, .001))])
    breakup = ramp(nt, surface, [(.37, (.03,)*3), (.6, (1.,)*3)])
    light = mix(nt, mix(nt, caust, breakup, 1., 'MULTIPLY'), fade, 1., 'MULTIPLY')
    plug(nt, light, bs, 'Emission Color')
    bs.inputs['Emission Strength'].default_value = 5.4
