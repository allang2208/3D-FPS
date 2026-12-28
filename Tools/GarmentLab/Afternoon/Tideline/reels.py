"""Assemble a synchronized selection reel and keyframe sheet directly from original mesh renders."""
import os,subprocess,json
from pathlib import Path
from directions import NAMES,STYLES
out=Path(os.environ['TIDE_REVIEW'])
ff=os.environ['TIDE_FFMPEG']
gold='0xF7D29A';paper='0xEDF3F3';blue='0x8FD5EA';line='0x375067';ink='0x0F1B2C'
def draw(s,x,y,fs,col=paper,bold=False):
    return "drawtext=fontfile='%s':text='%s':fontsize=%d:fontcolor=%s:x=%s:y=%s"%('msyhbd.ttc'if bold else 'msyh.ttc',s,fs,col,x,y)
def run(sources,graph,name,*params):
    cmd=[ff,'-loglevel','error','-y','-nostdin','-filter_complex_threads','3']
    for f in sources:cmd+=['-i',str(out/f)]
    cmd+=['-filter_complex',graph,'-map','[render]','-an','-threads','4',*params,str(out/name)]
    subprocess.run(cmd,cwd='C:/Windows/Fonts',check=True)
    print(name,flush=True)
def reel(gif=False,side=False):
    movies=[f'Tide_v{j+1:02d}'+('_side'if side else '')+'.mp4' for j in range(4)]
    w,h,title,gap=(288,400,41,4) if gif else (468,650,68,8)
    cols=2 if gif else 4
    graph=[]
    for j in range(4):
        y=10 if gif else 16
        size=18 if gif else 26
        sub=draw(f'{j+1:02d}',15 if gif else 23,y+1,size,gold,True)
        sub+=','+draw(NAMES[j],52 if gif else 78,y,size,paper,True)
        sub+=','+draw(['平展','斜切','上引','回身'][j],'w-tw-18',y+2 if gif else y+6,13 if gif else 18,blue)
        graph.append(f'[{j}:v]'+('fps=20,'if gif else '')+f'scale={w}:{h}:flags=lanczos,setsar=1,pad={w}:{h+title}:0:{title}:color={ink},'+sub+f'[c{j}]')
    layout='|'.join(str((i%cols)*(w+gap))+'_'+str((i//cols)*(h+title+gap))for i in range(4))
    graph.append('[c0][c1][c2][c3]xstack=inputs=4:layout='+layout+':fill='+line+':shortest=1[stack]')
    if gif:
        graph.append('[stack]split[v][p];[p]palettegen=max_colors=252:stats_mode=full[pal];[v][pal]paletteuse=dither=bayer:bayer_scale=4[render]')
        run(movies,';'.join(graph),'PREVIEW_Tide.gif','-loop','0')
    else:
        graph.append('[stack]format=yuv420p[render]')
        run(movies,';'.join(graph),'Tide_'+('side'if side else 'compare')+'.mp4','-c:v','libx264','-crf','15','-movflags','+faststart')
def sheet():
    keys=[42,74,90,114,143]
    pictures=[f'v{i+1:02d}_{f:03d}.png' for i in range(4)for f in keys]
    w,h=252,350
    layers=[f'[{i}:v]scale={w}:{h}:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[m{i}]'for i in range(20)]
    layout='|'.join(str((i%5)*(w+4))+'_'+str((i//5)*(h+6))for i in range(20))
    layers.append(''.join(f'[m{i}]'for i in range(20))+f'xstack=inputs=20:layout={layout}:fill={ink}:shortest=1,pad=1452:1580:148:128:color={ink}[plates]')
    txt=[draw('午后  /  潮线',32,22,33,gold,True),draw('变身动作提案     ·     2.40 秒     /     60 fps     /     无特效', 'w-tw-32',32,19,blue)]
    for i,name in enumerate(NAMES):
        txt.extend([draw(f'0{i+1}',41,259+356*i,33,gold,True),draw(name,39,309+356*i,23,paper,True)])
    for i,key in enumerate(keys):
        txt.append(draw(f'F{key:03d}   '+['收船','展开','掠面','踏稳','守势'][i],183+256*i,87,20,paper))
    layers.append('[plates]'+','.join(txt)+'[render]')
    run(pictures,';'.join(layers),'PREVIEW_Tide_sheet.png','-frames:v','1','-compression_level','5')
if __name__=='__main__':sheet();reel();reel(False,True);reel(True)
