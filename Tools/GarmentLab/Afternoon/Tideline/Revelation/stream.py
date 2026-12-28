"""Bake position and tint at 60 Hz in the same clock as the original R2 action.
Coordinates in millimetres. Vertex count bounds each packet, no geometry on disk outside the reveal.
"""
import struct,zlib,json
import numpy as np
from currents import root,geometry,tip,boat
data=bytearray()
for k in range(169):
    g=geometry(k)
    colors=(np.clip(g[:,3:7],0.,1.)*255.+.5).astype('u1')
    pos=np.rint(g[:,:3]*10.).astype('<i2')
    data.extend(struct.pack('<Ifff',len(pos),*(boat[k] if k<=48 else tip[k])))
    data.extend(np.column_stack([pos.view('u1'),colors]).tobytes())
header=struct.pack('<4sIII',b'TIDE',3,169,len(data))
dest=root/'Fx/TideR3.bin'
dest.write_bytes(header+zlib.compress(data,7))
print('TIDE_R3',dest.stat().st_size)
