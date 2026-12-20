"""Encode the 96 engine frames, and embed audition-only audio in a local picker."""
from pathlib import Path
import json,sys,subprocess,base64,soundfile as sf,io
import imageio_ffmpeg
frames,review,folder=map(Path,sys.argv[1:4])
def run(options):
    # Strip the unused UE render buffer after PNG's IEND when streaming frames to FFmpeg.
    proc=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','image2pipe','-framerate','25',
        '-c:v','png','-i','pipe:0',*options],stdin=subprocess.PIPE)
    with proc.stdin as pipe:
        for index in range(96):
            buf=(frames/('stone_%03d.png'%index)).read_bytes()
            n=buf.find(b'\x00\x00\x00\x00IEND\xae\x42\x60\x82')
            if n<0:raise ValueError('Unfinished render '+str(index))
            pipe.write(buf[:n+12])
    if proc.wait():raise RuntimeError('Video encode failed')
film=review/'StoneBreak.mp4'
run(['-an','-c:v','libx264','-preset','medium','-crf','16','-threads','5','-pix_fmt','yuv420p','-movflags','+faststart',str(film)])
run(['-filter_complex','[0:v]scale=768:432:flags=lanczos,hqdn3d=0:0:6:6,split[s][p];[p]palettegen=max_colors=256:stats_mode=full[pal];[s][pal]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle','-loop','0',str(review/'StoneBreak.gif')])
def b64(data):return base64.b64encode(data).decode('ascii')
samples={}
for file in sorted((folder/'Candidates').glob('*.wav')):
    x,r=sf.read(file)
    data=io.BytesIO()
    sf.write(data,x,r,format="WAV",subtype="PCM_16")
    samples[file.stem]=dict(wav=b64(data.getvalue()),time=len(x)/r)
html=Path(__file__).with_name("listen.html").read_text(encoding="utf-8")
html=html.replace('VIDEO_BYTES',b64(film.read_bytes())).replace('REEL_BYTES',b64((review/'ABCD.wav').read_bytes())).replace('AUDIO_FILES',json.dumps(samples))
(review/'StoneStudio.html').write_text(html,encoding='utf-8')
print("STONE outputs",[(p.name,p.stat().st_size) for p in review.iterdir() if p.is_file()])
