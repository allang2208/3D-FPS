"""Glazed parking bays around the existing balcony sliders. Keep BodySetup and door travel."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import *
start('GlazedPocket')
# Local asset is 1.5x on the map. Preserve the exact existing stop, door head, plinth and 280 mm pocket.
for x1,x2 in ((807.5,873.625),(1013.875,1080.)):
    box(((x1+x2)*.5,0,7),(x2-x1,28,14),'Black')
    for a in (x1+1.5,x2-1.5):
        for sy in (-1,1):box((a,sy*12.5,155.),(3.,3.,284.),'Black')
    for sy in (-1,1):
        y=sy*12.7
        p=[(x1+1.,y,13.5),(x2-1.,y,13.5),(x2-1.,y,299.),(x1+1.,y,299.)]
        face(p if sy<0 else p[::-1],'Pane',False,[(0,0),(1,0),(1,1),(0,1)])
    stop=x1+1. if x1<850 else x2-1.
    box((stop,0,155.),(2.,25.,284.),'Rubber')
box((943.75,0,333.875),(272.5,28,69.75),'Black')
emit(base/'Pockets','PocketGlass.blend')
