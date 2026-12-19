"""Side by side 1/3 speed from the same clock. Preserve viewing angle and label actual still frames."""
from encode import out,dest,ff,wait,frames
from pathlib import Path
import shutil
prev=out.parent/'DE50XViewStudy_R3_20261216'/'Frames'
def tile(i,rev,tag):
    color=('0xB6C2D3','0xFFC283')[i]
    return f"[{i}:v]scale=896:504:flags=lanczos,setsar=1,pad=896:564:0:60:color=0x10161e,drawbox=x=25:y=17:w=4:h=26:color={color}:t=fill,drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':text='{rev}    {tag}':fontcolor=white:fontsize=23:x=42:y=18[col{i}]"
def graph(a,b):
    return ';'.join([tile(0,'R3',a),tile(1,'R4',b),'[col0][col1]hstack=inputs=2,drawbox=x=894:y=0:w=4:h=ih:color=0x10161e:t=fill[ab]'])
def sheet(label,i,j,name):
    wait(j)
    ff('-i',prev/('%04d.png'%i),'-i',frames/('%04d.png'%j),'-filter_complex',graph(label+'     F'+str(i),label+'     F'+str(j)),'-map','[ab]','-frames:v','1',dest/name)
wait(552)
sheet('换弹',471,456,'Reload_Comparison.png')
ff('-threads','3','-framerate','20','-start_number','391','-i',prev/'%04d.png','-threads','3','-framerate','20','-start_number','391','-i',frames/'%04d.png',
    '-filter_complex_threads','4','-filter_complex',graph('换弹    1/3 速','换弹    1/3 速'),'-map','[ab]','-frames:v','142','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','5','-preset','fast','-crf','15','-movflags','+faststart',dest/'R3_R4_Slow.mp4')
ff('-i',dest/'03_Reload.mp4','-filter_complex','trim=end_frame=126,fps=20,scale=704:396:flags=lanczos,split[x][y];[y]palettegen=reserve_transparent=0[p];[x][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle','-loop','0',dest/'Reload.gif')
sheet('待机',77,77,'Idle_Comparison.png')
ff('-i',dest/'Idle_Comparison.png','-i',dest/'Reload_Comparison.png','-filter_complex','vstack','-frames:v','1',dest/'R3_R4_Comparison.png')
shutil.copyfile(frames/'0077.png',dest/'R4_Idle.png')
shutil.copyfile(frames/'0456.png',dest/'R4_Contact.png')
print('Comparison delivered')
