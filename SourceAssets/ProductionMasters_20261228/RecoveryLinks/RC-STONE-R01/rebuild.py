"""Offline UE 5.8 VillageMasonry relief check-kit reconstruction. No UE process or runtime writes."""
import argparse
import array
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import zipfile
import zlib

HERE = Path(__file__).absolute().parent
PROJECT = HERE.parents[3]
sys.path.insert(0, str(PROJECT / 'Tools/AssetHygiene/SourceConsolidation/WeaponCloseout'))
import blocks

BASE = 'WorldGeneration/TemperateHills/VillageMasonry/Relief/'
PKG = '/Game/' + BASE
PUB = 'ArtProduction/VillageMasonry/SurfaceRelief/20261120-210517-244/'
BANNER = b'\xc1\x83\x2a\x9e'
def check(ok, why):
    if not ok:
        raise ValueError(why)


def direct(path):
    path = Path(path).absolute()
    for parent in (*reversed(path.parents), path):
        try:
            st = parent.lstat()
        except FileNotFoundError:
            break
        check(not (getattr(st, 'st_file_attributes', 0) & 1024) and not parent.is_symlink(), parent)
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


def material_or_texture(name, src, height_blocks):
    """Read the editor-package record tables. Re-emit names/imports/exports and offsets."""
    check(src[:4] == BANNER and src[-4:] == BANNER, name)
    def u32(offset):
        return struct.unpack_from('<I', src, offset)[0]
    hdr = u32(44)
    k = 52 + 20 * u32(48)
    m = k + 4 + u32(k)
    check(src[k+4:m-1].decode() == PKG + name, name)
    n, start, _, end = struct.unpack_from('<IIII', src, m + 4)
    fields = m + 24 + u32(m + 20)
    _, _, ne, eo, ni, io_, _, after = struct.unpack_from('<8I', src, fields)
    check(io_ + ni*40 == eo and eo + ne*112 == after <= hdr, name)
    rebuilt = bytearray(src[:start])
    strings = []
    off = start
    for _ in range(n):
        length = struct.unpack_from('<i', src, off)[0]
        off += 4
        width = length if length > 0 else length * -2
        codec = 'utf-8' if length > 0 else 'utf-16le'
        token = src[off:off+width].decode(codec)
        check(token.endswith('\0'), name)
        strings.append(token[:-1])
        off += width
        rebuilt.extend(struct.pack('<i', length) + token.encode(codec) + src[off:off+4])
        off += 4
    check(off == end == len(rebuilt), name)
    rebuilt.extend(src[end:io_])
    imports = set()
    for j in range(ni):
        rec = struct.unpack_from('<10i', src, io_+40*j)
        token = strings[rec[5]]
        if token.startswith('/Game/'):
            imports.add(token)
        rebuilt.extend(struct.pack('<10i', *rec))
    payload = bytearray()
    shader = None
    for j in range(ne):
        pos = eo + j*112
        rec = struct.unpack_from('<6iIqq', src, pos)
        size, p = rec[-2:]
        body = src[p:p+size]
        check(p == hdr + len(payload) and len(body) == size, name)
        if name.startswith('MF_ReliefProjection') and b'#if VERTEXSHADER' in body:
            raw = next(v for v in re.findall(rb'[\x20-\x7e\n\r\t]{100,}', body) if b'#if VERTEXSHADER' in v)
            check(b'#endif' in raw, name)
            shader = raw
        rebuilt.extend(struct.pack('<6iIqq', *rec[:-2], len(body), hdr+len(payload)))
        rebuilt.extend(src[pos+44:pos+112])
        payload.extend(body)
    rebuilt.extend(src[after:hdr])
    rebuilt.extend(payload)
    pixels = None
    if name.startswith('T_'):
        # Reframe the losslessly encoded production source blocks. Metadata is branch-specific.
        h, = blocks.blocks(src)
        check(h['offset'] >= len(rebuilt) and h['method'] == 3 and h['exp'] == 18, name)
        check(h['raw'] in (4096**2, 4096**2*2) and b'4096x4096' in src[:h['offset']], name)
        depth = h['raw']//(4096**2)*8
        check(('TSF_G%d' % depth).encode() in src[:h['offset']], name)
        pixels = b''.join(blocks.decode(src, h))
        check(digest(pixels) == height_blocks[name], name)
        q = h['offset']
        rebuilt.extend(src[len(rebuilt):q+8])
        rebuilt.extend(struct.pack('>BBBBIQQ', h['method'], h['compressor'], h['level'], h['exp'],
                                   len(h['sizes']), len(pixels), h['hdr']+sum(h['sizes'])))
        rebuilt.extend(src[q+32:q+64])
        rebuilt.extend(struct.pack('>%dI' % len(h['sizes']), *h['sizes']))
        for size in h['sizes']:
            rebuilt.extend(src[len(rebuilt):len(rebuilt)+size])
        check(len(rebuilt) == q + h['packed'], name)
    rebuilt.extend(src[len(rebuilt):])
    check(rebuilt == src, name)
    return bytes(rebuilt), dict(imports=sorted(imports), names=n, exports=ne), shader, pixels


def png(raw):
    depth = len(raw) // (4096*4096) * 8
    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag+body))
    if depth == 16:
        pixels = array.array('H', raw)
        pixels.byteswap()
        raw = pixels.tobytes()
    stride = len(raw) // 4096
    rows = b''.join(b'\0' + raw[i:i+stride] for i in range(0,len(raw),stride))
    ihdr = struct.pack('>IIBBBBB',4096,4096,depth,0,0,0,0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', zlib.compress(rows, 2)) + chunk(b'IEND', b'')


def graph(info, release):
    nodes = {}
    for name, rec in info.items():
        nodes[name] = [p[len(PKG):] for p in rec['imports'] if p.startswith(PKG)]
        check(set(nodes[name]) <= set(info), name)
    order = []
    def visit(name, stack=()):
        check(name not in stack, name)
        if name in order:
            return
        for parent in nodes[name]:
            visit(parent, stack+(name,))
        order.append(name)
    roles = {}
    for name, role in sorted(release['materials'].items()):
        check(role['parent'] in nodes[name], name)
        visit(name)
        roles[name] = dict(**role, heights=[p for p in nodes[name] if p.startswith('T_')])
        check(len(roles[name]['heights']) == 2, name)
    check(len(order) == len(info) == 13 and len(roles) == 4, order)
    return dict(order=order, roles=roles, imports=nodes,
                external=sorted({p for node in info.values() for p in node['imports'] if not p.startswith(PKG)}))


def build(z, emit, current):
    def patched(src, edits):
        buf = bytearray(src)
        for off, value in edits:
            value = bytes.fromhex(value)
            buf[off:off+len(value)] = value
        return bytes(buf)
    rules = json.loads(z.read('recipe.json'))
    release = rules['current_graph'] if current else json.loads(z.read('published.json'))
    info = {}
    for pkg in sorted(release['packages']):
        name = pkg.split('/')[-1]
        src = z.read(name)
        if name.startswith('T_') and not current:
            # Current image content plus a compact set of original package identity fields.
            src = patched(src, rules['identities'][name])
        data, info[name], shader, pixels = material_or_texture(name, src, rules['pixels'])
        check(digest(data) == rules['active' if current else 'expected'][name], name)
        emit('ReliefCheck/Content/' + BASE + name + '.uasset', data)
        if pixels is not None:
            emit('Height/' + name + '.png', png(pixels))
        if shader:
            emit('Custom/' + name + '.hlsl', shader)
        if not current and name == rules['failed']['name']:
            failed = patched(data, rules['failed']['fields'])
            out, _, _, height = material_or_texture(name, failed, rules['pixels'])
            check(digest(out) == rules['failed']['sha256'] and height == pixels, name)
            emit('HistoricalOnly/Content/' + BASE + name + '.uasset', out)
    emit('ReliefCheck/graph.json', encode(graph(info, release)))


def inputs(data, current):
    rules = direct(HERE / 'recipe.json').read_bytes()
    spec = json.loads(rules)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        if current:
            # The live branch is independent of every historical host and identity patch.
            z.writestr('recipe.json', encode({k:spec[k] for k in ('active','pixels','current_graph')}))
        else:
            z.writestr('recipe.json', rules)
            release = direct(data/PUB/'published.json').read_bytes()
            check(digest(release) == spec['release'], 'release changed')
            z.writestr('published.json', release)
        for name in spec['expected']:
            folder = data if current or name.startswith('T_') else data/PUB
            src = direct(folder/'Content'/BASE/(name+'.uasset')).read_bytes()
            check(digest(src) == spec['active' if current else 'source'][name], 'Source changed: ' + name)
            z.writestr(name, src)
    return buf.getvalue()


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, default=Path(os.getenv('FPSGAME_DATA_ROOT','F:/FPSGAMEData')))
    parser.add_argument('--out', type=Path, help='new directory, never an existing host or content root')
    parser.add_argument('--isolate', action='store_true')
    parser.add_argument('--historical', action='store_true', help='also recover the failed-output identity, never publish')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.isolate:
        check(not args.worker and not args.out, 'isolate takes data only')
        cmd = [sys.executable, '-I', '-B', __file__, '--worker']
        proc = subprocess.run(cmd + (['--historical'] if args.historical else []),
                              input=inputs(args.data, not args.historical), stdout=subprocess.PIPE, check=True)
        sys.stdout.buffer.write(proc.stdout)
        return
    out = args.out
    if args.worker:
        check(not out, 'no worker output directory')
        blocks.codec()  # Load installed offline decompressor before closing all filesystem access.
        import codecs
        for codec in ('cp437', 'utf-16le'):
            codecs.lookup(codec)
        def audit(event, args):
            if event in ('open','os.listdir','os.scandir','socket.connect','subprocess.Popen','ctypes.dlopen'):
                raise PermissionError(event)
        sys.addaudithook(audit)
        buf = sys.stdin.buffer.read()
    else:
        buf = inputs(args.data, not args.historical)
    if out:
        direct(out).mkdir(exist_ok=False)
    files = {}
    def emit(name, buf):
        files[name] = dict(bytes=len(buf), sha256=digest(buf))
        if out:
            target = direct(out/name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as fp:
                fp.write(buf)
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        build(z, emit, not args.historical)
    sys.stdout.buffer.write(encode(files))


if __name__ == '__main__':
    run()
