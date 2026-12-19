"""Equal-frame and equal-scale close-ups of two display motions. One-third speed, no invented frames."""
from encode import out, frames, dest, ff, wait
from pathlib import Path
old=out.parent/'DE50XViewStudy_R2_20261216'/'Frames'
def pair(name,tag,a,b,x,y,w,h,n):
    wait(b)
    inputs=[];filters=[]
    for i,(directory,revision,color) in enumerate(((old,'R2','0xB8C9DA'),(frames,'R3','0xFFCC80'))):
        inputs+=['-threads','3','-framerate','20','-start_number',a,'-i',directory/'%04d.png']
        filters.append(f"[{i}:v]crop={w}:{h}:{x}:{y},scale=880:544:flags=lanczos,setsar=1,pad=880:608:0:64:color=0x10161e,drawbox=x=26:y=18:w=4:h=28:color={color}:t=fill,drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':text='{revision}    {tag}':fontcolor=white:fontsize=24:x=43:y=19[col{i}]")
    filters.append('[col0][col1]hstack=inputs=2,drawbox=x=878:y=0:w=4:h=ih:color=0x10161e:t=fill[ab]')
    ff(*inputs,'-filter_complex_threads','4','-filter_complex',';'.join(filters),'-map','[ab]','-frames:v',b-a+1,'-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','6','-preset','fast','-crf','14','-movflags','+faststart',out/(name+'.mp4'))
    ff('-i',out/(name+'.mp4'),'-vf',f"select=eq(n\\,{n-a})",'-frames:v','1',dest/(name+'.png'))
    print('Exported',name,flush=True)
pair('LeftHand','换弹',443,494,192,266,880,544,457)
pair('Grip','检视',131,200,496,218,880,544,157)
listing=out/'comparison.txt'
listing.write_text("file 'Grip.mp4'\nfile 'LeftHand.mp4'\n")
ff('-f','concat','-safe','1','-i',listing,'-map','0:v','-an','-c:v','copy','-movflags','+faststart',dest/'R2_R3_Slow.mp4')
ff('-i',dest/'R2_R3_Slow.mp4','-filter_complex','fps=20,scale=968:334:flags=lanczos,split[x][y];[y]palettegen=reserve_transparent=0[p];[x][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle','-loop','0',dest/'R2_R3_Slow.gif')
ff('-i',dest/'Grip.png','-i',dest/'LeftHand.png','-filter_complex','vstack','-frames:v','1',dest/'R2_R3_Contact.png')
