"""Preserve the complete on-disk state of a small queued package set before saving."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat


def protect_group(folder, previous, target, ticket):
    """Keys are flat asset names. None means the package was originally absent.

    Do not restore automatically. A partial disk save requires the operator to
    compare the observed package states to the ticket and current ownership.
    """
    if not ticket or os.environ.get('FPSGAME_QUEUE_BATCH') != ticket:
        raise RuntimeError('Package backup requires the original import ticket')
    if target.resolve() != target or os.path.lexists(target) or folder.resolve() != folder:
        raise RuntimeError('Invalid or occupied package recovery directory')
    target.mkdir(parents=True, exist_ok=False)
    saved = {}
    for name, digest in previous.items():
        if not name.isidentifier():
            raise ValueError(name)
        p = folder / (name + '.uasset')
        # These two releases consist solely of standalone uasset files.
        if any(os.path.lexists(p.with_suffix(ext)) for ext in ('.uexp', '.ubulk', '.uptnl', '.m.ubulk')):
            raise RuntimeError(f'Additional files require a new recovery plan: {name}')
        if digest is None:
            if os.path.lexists(p):
                raise FileExistsError(p)
            saved[name] = None
            continue
        info = p.stat()
        if p.resolve() != p or info.st_nlink != 1 or info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
            raise RuntimeError(f'Redirected, shared or protected: {p}')
        data = p.read_bytes()
        if sha256(data).hexdigest() != digest:
            raise RuntimeError(f'Package drift: {p}')
        copy = target / p.name
        with copy.open('xb') as output:
            output.write(data)
        if sha256(copy.read_bytes()).hexdigest() != digest or not os.path.samestat(info, p.stat()):
            raise RuntimeError(f'Package recovery copy mismatch: {p}')
        saved[name] = {'sha256':digest,'size':info.st_size,'fileId':str(info.st_ino)}
    manifest = {'ticket':ticket, 'source':str(folder), 'packages':saved}
    path = target / 'before.json'
    with path.open('x',encoding='utf-8') as output:
        json.dump(manifest,output,indent=2)
    if json.loads(path.read_bytes()) != manifest:
        raise RuntimeError('Incomplete pre-save receipt')
    return str(path)
