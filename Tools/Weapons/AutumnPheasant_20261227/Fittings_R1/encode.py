from loc import *
import subprocess,imageio_ffmpeg
with subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','image2pipe','-framerate','30','-vcodec','png','-i','pipe:0','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','15','-movflags','+faststart',str(REV/'AP725_Reload.mp4')],stdin=subprocess.PIPE) as enc:
    for i in range(572,789,2):
        enc.stdin.write((WORK/'FinalFrames'/('%04d.png'%i)).read_bytes())
    enc.stdin.close()
    if enc.wait():raise RuntimeError('Video output')
