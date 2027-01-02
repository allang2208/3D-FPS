"""Preserve face-varying attributes on single and repeated polygons in UE rigid FBX exports.
Share the vetted local skeleton/motion importer with the long guns, extend only color handling."""
from pathlib import Path
import hashlib
def colors(raw,old,rebuilt,count,source):
    layers=[k for k in raw if k.startswith('/LayerElementColor/Colors')]
    need(len(layers)==len(old.color_attributes),source)
    for i,k in enumerate(layers):
        src=old.color_attributes[i];need(src.domain=='CORNER',src.name)
        ix=raw['/LayerElementColor/ColorIndex'+'#'*i]
        table=raw[k].reshape(-1,4)
        need(len(ix)==count*3 and ix.min()>=0 and ix.max()<len(table),source)
        rgba=table[ix].astype('<f4').ravel()
        # Keep the FBX sRGB layer on corners. Preserve an unquantized linear layer as well.
        attr=rebuilt.color_attributes.new(name=src.name,type='BYTE_COLOR',domain='CORNER')
        attr.data.foreach_set('color_srgb',rgba)
        seen=np.empty_like(rgba);attr.data.foreach_get('color_srgb',seen)
        need(np.max(np.abs(seen-rgba))<=1/255+1e-6,source)
        original=rebuilt.attributes.new(name='UEColorRaw_'+str(i),type='FLOAT_COLOR',domain='CORNER')
        original.data.foreach_set('color',rgba)
        original.data.foreach_get('color',seen)
        need(np.array_equal(seen,rgba),source)
def color_map(m):
    out={}
    for layer in m.color_attributes:
        a=np.empty(4*len(layer.data),dtype='f4')
        layer.data.foreach_get('color'if layer.data_type=='FLOAT_COLOR'else 'color_srgb',a)
        need(np.isfinite(a).all(),m.name)
        out[layer.name]=dict(hash=digest(a.tobytes()),domain=layer.domain,kind=layer.data_type)
    return out
p=Path(__file__).resolve().with_name('long_products.py')
code=p.read_text(encoding='utf8')
for a,b in [('and uvs>=1 and not old.vertex_colors',''),
            ('    rebuilt.uv_layers.active_index=old.uv_layers.active_index','    colors(raw,old,rebuilt,count,source)\n    if uvs:rebuilt.uv_layers.active_index=old.uv_layers.active_index'),
            ("    mats=raw['/LayerElementMaterial/Materials'].astype('<i4')","    mats=raw['/LayerElementMaterial/Materials'].astype('<i4')\n    if len(mats)==1:mats=np.repeat(mats,count)\n    need(len(mats)==count,source)"),
            ('mesh[ob.name]=dict(reinstated=', 'mesh[ob.name]=dict(colors=color_map(m),reinstated='),
            ("        report[key]=dict(mesh=mesh,", "        for ob in bpy.context.scene.objects:\n            if ob.type=='MESH':need(color_map(ob.data)==mesh[ob.name]['colors'],ob.name)\n        report[key]=dict(mesh=mesh,")]:
    if code.count(a)!=1:raise ValueError(a)
    code=code.replace(a,b)
exec(compile(code,str(p),'exec'),globals())
