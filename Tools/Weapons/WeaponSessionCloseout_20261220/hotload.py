"""Prepare a read-only snapshot of the project's asset-registry cache in the scoped test user folder."""
from pathlib import Path
import shutil,os
def cache(user,project):
    folder=user/'Intermediate'
    folder.mkdir(parents=True,exist_ok=True)
    src=project/'Intermediate/CachedAssetRegistry'
    if src.is_dir():
        for f in src.iterdir():
            out=folder/src.name/f.name
            if f.is_file() and not out.exists():
                out.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(f,out)
    d=src.parent/'CachedAssetRegistryDiscovery.bin'
    if d.exists() and not (folder/d.name).exists():shutil.copy2(d,folder/d.name)
