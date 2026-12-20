import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
sc=open_file(dest/'EA_R4_Construction.blend')
sc.cycles.samples=12
sc.render.resolution_percentage=51
for label in (sys.argv[sys.argv.index('--')+5:] or ['Rifle','Guard','Receiver','Claws']):
    camera(sc,*cams[label]);shot(sc,work,label,1376)
