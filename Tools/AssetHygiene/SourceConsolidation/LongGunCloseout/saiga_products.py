"""Saiga's grip also carries a per-corner color mask. Extend the pinned multi-face recipe locally."""
from pathlib import Path
def restore_mask(raw,old,rebuilt,count,source):
    layers=[k for k in raw if k.startswith('/LayerElementColor/Colors')]
    if not layers:
        need(not old.color_attributes,source)
        return
    need(len(layers)==len(old.color_attributes)==1 and old.color_attributes[0].domain=='CORNER',source)
    ix=raw['/LayerElementColor/ColorIndex']
    table=raw['/LayerElementColor/Colors'].reshape(-1,4)
    need(len(ix)==count*3 and ix.min()>=0 and ix.max()<len(table),source)
    rgba=table[ix].astype('<f4').ravel()
    need(np.all((rgba==0)|(rgba==1)),source)
    attr=rebuilt.color_attributes.new(name=old.color_attributes[0].name,type='BYTE_COLOR',domain='CORNER')
    attr.data.foreach_set('color_srgb',rgba)
    seen=np.empty_like(rgba);attr.data.foreach_get('color_srgb',seen)
    need(np.array_equal(seen,rgba),source)
    rebuilt['mask_sha256']=digest(rgba.tobytes())
def read_mask(mesh):
    expected=mesh.get('mask_sha256','')
    if expected:
        c=mesh.color_attributes[0];rgba=np.empty(4*len(c.data),dtype='<f4')
        c.data.foreach_get('color_srgb',rgba)
        need(digest(rgba.tobytes())==expected,mesh.name)
    return expected
# Preserve the other guns' already recorded solver hash. The private working copy
# contains a checked edition of long_products.py, and only that edition is used.
p=Path(__file__).resolve().with_name('long_products.py')
code=p.read_text(encoding='utf8')
for a,b in [('and uvs>=1 and not old.vertex_colors','and uvs>=1'),
            ('    rebuilt.uv_layers.active_index=', '    restore_mask(raw,old,rebuilt,count,source)\n    rebuilt.uv_layers.active_index='),
            ('mesh[ob.name]=dict(reinstated=', 'mesh[ob.name]=dict(mask=read_mask(m),reinstated='),
            ("        report[key]=dict(mesh=mesh,", "        for ob in bpy.context.scene.objects:\n            if ob.type=='MESH':need(read_mask(ob.data)==mesh[ob.name]['mask'],ob.name)\n        report[key]=dict(mesh=mesh,")]:
    if code.count(a)!=1:raise ValueError(a)
    code=code.replace(a,b)
exec(compile(code,str(p),'exec'),globals())
