"""Read-only November leaf baselines. Restore only to a new offline directory."""
from pathlib import Path
import hashlib
import json
import re
import zlib

ROOT = Path(__file__).resolve().parent
INDEX = json.loads((ROOT / 'index.json').read_text(encoding='utf-8-sig'))
FOLDER = 'WorldGeneration/TemperateHills/EcologyUpgrade/Materials/'


def unpack():
    compressed = (ROOT / 'first-save.deflate').read_bytes()
    if hashlib.sha256(compressed).hexdigest() != INDEX['sha256']:
        raise ValueError('Ecology baseline changed')
    raw = zlib.decompress(compressed)
    result = {}
    for name, member in INDEX['members'].items():
        if not re.fullmatch(FOLDER + r'MI_Leaf_[0-9a-f]{12}\.uasset', name):
            raise ValueError(name)
        offset = member['offset']
        data = raw[offset:offset + member['length']]
        if hashlib.sha256(data).hexdigest() != member['sha256']:
            raise ValueError(name)
        result[name] = data
    if len(result) != 13 or sum(map(len, result.values())) != len(raw):
        raise ValueError('Unexpected ecology baseline membership')
    return result


def restore(output):
    output = Path(output).absolute()
    if output.resolve() != output or '..' in output.parts:
        raise ValueError(output)
    members = unpack()
    output.mkdir(exist_ok=False)
    for name, data in members.items():
        target = output / 'Content' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)
        if target.read_bytes() != data:
            raise OSError(target)
    return len(members)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('new_directory', type=Path)
    print(restore(parser.parse_args().new_directory))
