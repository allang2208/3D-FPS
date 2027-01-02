"""Compatibility entry. Camera and clothing changes belong to the current wardrobe authors."""
from pathlib import Path
import runpy
if __name__ == '__main__':
    runpy.run_path(str(Path(__file__).with_name('publish_shared_body.py')), run_name='__main__')
