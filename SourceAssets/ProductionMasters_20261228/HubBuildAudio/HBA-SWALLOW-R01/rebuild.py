"""Rebuild approved WAV files from original recordings into a new directory."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess


def ffmpeg():
    configured = os.getenv('FPS_FFMPEG') or os.getenv('IMAGEIO_FFMPEG_EXE')
    if configured:
        exe = Path(configured)
        if not exe.is_absolute() or not exe.is_file():
            raise FileNotFoundError(exe)
        return str(exe)
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        candidate = shutil.which('ffmpeg')
        if candidate:
            return candidate
    local = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local'))
    for exe in sorted((local / 'Programs/Python').glob('Python*/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe')):
        if exe.is_file():
            return str(exe)
    raise RuntimeError('Set FPS_FFMPEG to the installed FFmpeg executable.')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, help='New work directory')
    parser.add_argument('--sounds', type=Path, help='Folder containing the original MP3 files')
    args = parser.parse_args()
    spec = json.loads((here / 'index.json').read_bytes())
    project = here.parents[3]
    src = args.sounds or Path(os.getenv('FPS_SOUND_SOURCE', project.parent / '资产/音效'))
    dest = (args.output or project / 'Work' / spec['id']).absolute()
    if dest.resolve() != dest or '..' in dest.parts or dest.is_relative_to(project / 'Content'):
        raise ValueError(dest)
    tool = ffmpeg()
    ready = {}
    for clip in spec['clips']:
        source = src / clip['source']
        if digest(source.read_bytes()) != clip['original']:
            raise ValueError('Recording changed: ' + str(source))
        pcm = subprocess.check_output([tool, '-nostdin', '-loglevel', 'error', '-i', str(source),
                                       '-map', '0:a:0', '-vn', '-ar', str(clip['rate']),
                                       '-ac', '2', '-f', 's16le', 'pipe:1'])
        if digest(pcm) != clip['pcm']:
            raise ValueError('PCM mismatch. Check FFmpeg version and source: ' + str(source))
        # Preserve the original RIFF metadata, including the source creation date.
        wav = bytes.fromhex(clip['header']) + pcm + bytes.fromhex(clip['trailer'])
        if digest(wav) != clip['wave']:
            raise ValueError(clip['asset'])
        ready[clip['wav']] = wav
    dest.mkdir(parents=True, exist_ok=False)
    for name, data in ready.items():
        path = dest / name
        if not path.is_relative_to(dest) or path.resolve() != path or '..' in path.parts:
            raise ValueError(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)
        if path.read_bytes() != data:
            raise IOError(path)


if __name__ == '__main__':
    main()
