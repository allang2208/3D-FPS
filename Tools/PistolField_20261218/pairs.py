"""Arrange independent viewport recordings at their capture speed, with labels outside each viewport."""
from record import *
import shutil
dst=job/'Delivery';dst.mkdir(exist_ok=True);tmp=job/'pair-edit';tmp.mkdir(exist_ok=True)
shutil.copyfile('C:/Windows/Fonts/msyh.ttc',tmp/'display.ttc')
font='drawtext=fontfile=display.ttc:fontsize=21:fontcolor=white'
titles={'ue_m1911':'M1911','ue_pit_viper2011':'Pit Viper','ue_desert_eagle':'沙漠之鹰','ue_kukri':'弯刀','ue_tactical_hatchet':'战斧','ue_wooden_torch':'火把','ue_crystal_dagger':'晶牙匕首','ue_alchemy_spellbook':'魔法书','ue_wooden_buckler':'圆盾','ue_apprentice_staff':'学徒长杖'}
def caption(name):
    if '+' not in name:return titles[name]+'   /   单持'
    a,b=name.split('+');return '主手  '+titles[a]+'      副手  '+titles[b]
def build(takes,stem):
    files=[]
    for i,keys in enumerate(takes):
        args=[ff,'-loglevel','error','-y']
        for folder in keys:
            m=metrics(folder)
            if not m['continuous'] or m['peak_speed']<100 or m['end']>.03:raise ValueError(m)
            args+=['-framerate',str(m['fps']),'-i',str(folder/'frame_%04d.png')]
        filters=[]
        for j,folder in enumerate(keys):
            label=caption(folder.name)
            accent='#7de8da' if j else '#ebb979'
            filters.append(f"[{j}:v]scale=768:432:flags=lanczos,pad=774:498:3:60:color=#101923,drawbox=x=22:y=20:w=4:h=22:color={accent}:t=fill,{font}:text='{label}':x=40:y=18[v{j}]")
        filters.append('[v0][v1]hstack=inputs=2:shortest=1')
        fn=stem+str(i)+'.mp4'
        sp.run(args+['-filter_complex',';'.join(filters),'-an','-c:v','libx264','-threads','4','-crf','17','-preset','veryfast','-pix_fmt','yuv420p',fn],cwd=tmp,check=True)
        files.append(fn)
    (tmp/'takes.txt').write_text(''.join(["file '"+k+"'\n" for k in files]))
    sp.run([ff,'-loglevel','error','-y','-f','concat','-safe','0','-i','takes.txt','-c','copy','-movflags','+faststart',str(dst/(stem+'.mp4'))],cwd=tmp,check=True)
if __name__=='__main__':
    folder=base/sys.argv[1]
    both=[['ue_m1911+ue_kukri','ue_kukri+ue_m1911'],['ue_pit_viper2011+ue_tactical_hatchet','ue_tactical_hatchet+ue_pit_viper2011'],['ue_m1911+ue_alchemy_spellbook','ue_apprentice_staff+ue_m1911'],['ue_desert_eagle+ue_wooden_buckler','ue_crystal_dagger+ue_pit_viper2011'],['ue_pit_viper2011+ue_wooden_torch','ue_wooden_torch+ue_desert_eagle']]
    def take(k):
        corrected=base/'Final'/k
        return corrected if (corrected/'samples.csv').exists() else folder/k
    batch=[[take(k) for k in row] for row in both]
    build(batch,'Mixed')
