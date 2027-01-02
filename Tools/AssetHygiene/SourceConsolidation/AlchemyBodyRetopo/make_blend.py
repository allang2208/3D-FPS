from assemble import export,register,model,vec,child,save,sha,BLENDER
from pathlib import Path
import numpy as np,subprocess,sys,shutil,json
def editable(delivery,work,mother,script):
    output=delivery/'AlchemyBody_Game.blend'
    with (work/'editable.log').open('x',encoding='utf8')as log:
        subprocess.run([BLENDER,'--background','--factory-startup','--python-exit-code','2','--python',script,'--',work,mother,output],check=True,stdout=log,stderr=subprocess.STDOUT)
    return sha(output)
