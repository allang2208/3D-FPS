# Injected into the private V2 export script only. Authoring masters remain untouched.
def pin_high_bevel(obj, part, lod):
    import hashlib
    import base64
    import zlib
    import numpy as np
    data = json.loads((OUT_ROOT/'high_bevel.json').read_bytes())
    layer = data['sources'][part]['layers'][str(lod)]
    me = obj.data
    coords = np.empty(len(me.vertices)*3, dtype='<f4')
    me.vertices.foreach_get('co',coords)
    if len(me.loops) != layer['corners'] or hashlib.sha256(coords.tobytes()).hexdigest() != layer['coordinates_sha256']:
        raise ValueError('Different geometry from the approved high-tier bevel')
    channel = me.uv_layers[0].data
    # High-tier bottle UVMap only. The three rounding bits cannot encode a UV.
    # Refuse to map if any source coordinate differs by more than three float steps.
    raw = np.empty(len(channel)*2,dtype='<f4')
    channel.foreach_get('uv',raw)
    bits = raw.view('<u4').astype('<i8')
    low = np.frombuffer(zlib.decompress(base64.b64decode(layer['low3'])),dtype='u1')
    delta = ((low - bits + 4) % 8) - 4
    target = (bits+delta).astype('<u4').view('<f4')
    if np.max(np.abs(delta)) > 3 or np.max(np.abs(raw-target)) > 2.5e-7:
        raise ValueError('Changes larger than bevel interpolation rounding')
    if hashlib.sha256(target.tobytes()).hexdigest()!=layer['uv_sha256']:
        raise ValueError('Unrecognized UV map or changed corner order')
    channel.foreach_set('uv',target)
    print('BEVEL_SEAM',part,lod,len(channel),np.count_nonzero(delta),np.max(np.abs(delta)),flush=True)
