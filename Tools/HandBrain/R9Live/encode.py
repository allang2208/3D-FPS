"""Encode frames produced by the installed HandBrain actor."""
from pathlib import Path
import json,subprocess
import av,imageio_ffmpeg,numpy as np

out=Path('F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_R9Live_20261226')
root=Path(__file__).resolve().parents[3]
frames=root/'Work/HandBrainR9Live/frames'
receipt=json.loads((out/'capture.json').read_text())
for key in ('caught','escape'):
    movie=out/(key+'.mp4')
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-threads','3',
        '-framerate','60','-i',str(frames/key/'%04d.png'),'-an','-vf',
        'hqdn3d=1.9:1.5:1.6:1.4,scale=iw:ih:out_color_matrix=bt709,format=yuv420p',
        '-c:v','libx264','-threads','4','-preset','fast','-crf','16','-g','30','-r','60',
        '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',str(movie)],check=True)
    with av.open(str(movie)) as stream:
        stream.streams.video[0].codec_context.thread_count=2
        pts=[f.time for f in stream.decode(video=0)]
    if len(pts)!=129 or max(abs(np.diff(pts)-1/60))>1.e-4:raise RuntimeError(key+' frame cadence')
    receipt[key].update(decoded=len(pts),hz=60)
    print(key,receipt[key])
(out/'encoded.json').write_text(json.dumps(receipt,indent=2))
