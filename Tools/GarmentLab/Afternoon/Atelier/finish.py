"""Assemble both dressed states on Kaitlin; the R4 source and its releases remain immutable."""
from needle import *
import leather,armour
for combat,mode in [(False,'Traveler'),(True,'WhiteDragon')]:
    M.parts=[];M.all_layers={}
    for key in charts:M.all_layers[key]=M.dress(key,combat,True)
    basis.coat=basis.Section(['Coat','Tunic']);basis.cape=basis.Section(['Mantle'])
    basis.underlays();basis.face_insert();M.fingers();armour.gauntlets()
    wraps();patchwork(combat)
    leather.boots(1);leather.boots(-1)
    if combat:
        basis.quilt();armour.plates();leather.belt(True)
    front,back=leather.case()
    leather.sling(front,back,combat)
    M.export(mode)
