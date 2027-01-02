"""Editable leaf BGRA and bit-identical bulk reconstruction for the two approved 5.8 packages."""
from pathlib import Path
import sys, os, hashlib, json, ctypes as ct, struct, re
from PIL import Image
import numpy as np

def sha(b):
    return hashlib.sha256(b).hexdigest()

def need(ok, obj):
    if not ok:
        raise ValueError(obj)

def make(raw, header, package):
    b, p, i = ct.c_int, ct.c_void_p, ct.c_ssize_t
    compressor = blocks.codec().OodleLZ_Compress
    compressor.argtypes = [b, p, i, p, b, p, p, p, p, i]
    compressor.restype = i
    step = 1 << header['exp']
    need(header['compressor'] == 3 and header['method'] == 3 and header['level'] == 3 and step == 262144,
         'This recipe only accepts the registered Kraken-3 texture blocks.')
    scratch = ct.create_string_buffer(step + 65536)
    output = bytearray()
    lengths = []
    preserved = []
    frame = header['offset'] + header['hdr']
    for offset in range(0, len(raw), step):
        part = raw[offset:offset + step]
        n = compressor(8, part, len(part), scratch, 3, None, None, None, None, 0)
        need(0 < n < len(scratch), n)
        payload = part if n >= len(part) else scratch.raw[:n]
        idx = offset // step
        src = package[frame:frame+header['sizes'][idx]]
        frame += len(src)
        if src != payload:
            # Some editor streams used a different Kraken build. Both streams
            # must decode to the same independently regenerated pixel deltas.
            def decompress(payload):
                h=dict(method=3,raw=len(part),offset=0,hdr=0,exp=header['exp'],
                       sizes=(len(payload),),packed=len(payload))
                return b''.join(blocks.decode(payload,h))
            need(decompress(payload)==part==decompress(src),'different image data')
            preserved.append(dict(index=idx,regeneratedBytes=len(payload),sourceBytes=len(src),
                                  rawSHA256=sha(part),sourceSHA256=sha(src),regeneratedSHA256=sha(payload)))
            payload=src
        lengths.append(len(payload))
        output.extend(payload)
    need(tuple(lengths) == tuple(header['sizes']), 'codec changed block sizes')
    sizes = struct.pack('>' + str(len(lengths)) + 'I', *lengths)
    return sizes + bytes(output), preserved

def recover(f, spec, out, emit):
    data = f.read_bytes()
    need(sha(data) == spec['sha256'], f)
    header, = blocks.blocks(data)
    pos = header['offset']
    prefix = data[:pos]
    need(all(s in prefix for s in (b'4096x4096', b'UE Delta', b'TSF BGRA8', spec['package'].encode())), 'unexpected package')
    delta = b''.join(blocks.decode(data, header))
    need(sha(delta) == spec['delta'], 'unexpected pixel data')
    # Source format BGRA8. Both verified package inputs start a new vertical
    # predictor every 32 rows, independent of 256-KiB Kraken frame boundaries.
    coded = np.frombuffer(delta, dtype=np.uint8).reshape(128, 32, 4096, 4)
    pixels = np.cumsum(coded, axis=1, dtype=np.uint8)
    bgra = pixels.tobytes()
    need(sha(bgra) == spec['bgra'], 'pixel mismatch')
    # Generate lossless, uncompressed TGA in memory and read it as an editor
    # would. Top-left origin, 8 alpha bits. Preserve all packed channels.
    tga = struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, 4096, 4096, 32, 0x28) + bgra
    pixels2 = Image.frombytes('RGBA', (4096, 4096), tga[18:], 'raw', 'BGRA')
    need(pixels2.tobytes('raw', 'BGRA') == bgra, 'TGA channel mismatch')
    encoded = np.empty_like(pixels)
    encoded[:, 0] = pixels[:, 0]
    encoded[:, 1:] = np.diff(pixels, axis=1)
    need(sha(encoded.tobytes()) == spec['delta'], 'predictor mismatch')
    payload, variations = make(encoded.tobytes(), header, data)
    need([v['index'] for v in variations]==spec['frameExceptions'], 'codec drift')
    stop = pos + header['packed']
    # Retain the current package's object table, source identity, payload
    # metadata and trailer. Match exact original coding for approved exceptions.
    rebuilt = data[:pos + 64] + payload + data[stop:]
    need(rebuilt == data, 're-encoded package mismatch')
    if emit:
        for name, body in [(f.stem+'.tga', tga), (f.name, rebuilt)]:
            dest = out / name
            with dest.open('xb') as fd:
                fd.write(body)
            need(sha(dest.read_bytes()) == sha(body), dest)
    return dict(package=spec['package'], rebuiltSHA256=sha(rebuilt), sourceSHA256=sha(data),
                pixelSHA256=sha(bgra), deltaSHA256=sha(delta), tgaSHA256=sha(tga),
                blocks=len(header['sizes']), dimensions=[4096,4096], frameBytes=len(payload),
                outsideFrameBytes=len(rebuilt)-len(payload), srgb=spec['srgb'],
                tgaBytes=len(tga), exact=True, compressionVariants=variations,
                identicalRecompressed=len(header['sizes'])-len(variations))

def main():
    global blocks
    contract = Path(sys.argv[1]).resolve(strict=True)
    root = contract.parent
    out = Path(sys.argv[2]).resolve()
    emit = '--export' in sys.argv[3:]
    job = json.loads(contract.read_bytes())
    need(sha(Path(__file__).read_bytes()) == job['engine'], 'recipe changed')
    inputs = {contract, Path(__file__).resolve(strict=True),root / 'blocks.py'}
    expected = {root / key : val for key, val in job['textures'].items()}
    need(len(expected) == 2 and all(k.parent == root and k.resolve(strict=True) == k for k in expected), 'input not isolated')
    inputs.update(expected)
    need(sha((root/'blocks.py').read_bytes()) == job['reader'], 'reader changed')
    engine = Path(os.environ.get('FPSGAME_ENGINE_ROOT', 'E:/Program Files (x86)/UE_5.8/Engine')).resolve()
    codec = engine/'Binaries/DotNET/CsvTools/runtimes/win-x64/native/oo2core.dll'
    need(sha(codec.read_bytes()) == job['codec'], 'codec mismatch')
    imports = Path(sys.base_prefix).resolve()
    accessed = set()
    def audit(event, args):
        if event == 'open' and isinstance(args[0], (bytes, str)):
            p = Path(os.fsdecode(args[0])).resolve()
            if p in inputs:
                need(not (args[2] & (os.O_CREAT|os.O_TRUNC|os.O_RDWR|os.O_WRONLY)), 'input write')
                accessed.add(p.name)
            elif p.parent != out and not p.is_relative_to(imports) and p != codec:
                raise PermissionError(str(p))
        elif event in ('socket.connect','socket.bind','subprocess.Popen','os.system'):
            raise PermissionError(event)
    sys.addaudithook(audit)
    sys.path.insert(0, str(root))
    import blocks
    need(Path(blocks.__file__).resolve() == root/'blocks.py', 'reader location')
    rows = [recover(f, spec, out, emit) for f, spec in expected.items()]
    print(json.dumps(dict(verified=True, codec=job['codec'], read=sorted(accessed), outputs=rows,
                          export=emit, mode='BGRA8 / 32-row Delta / Kraken-3 / package recompilation',
                          environment=dict(python=sys.version.split()[0],numpy=np.__version__)), ensure_ascii=True))

if __name__ == '__main__':
    main()
