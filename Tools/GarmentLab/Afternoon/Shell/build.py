"""Fold the R6 cloth and assemble the new shell on the R5 fitted blocks."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Atelier'))
from needle import M,basis,charts,patchwork,wraps
import armour,leather,lamella
for combat,mode in [(False,'Traveler'),(True,'WhiteDragon')]:
    M.parts=[];M.all_layers={}
    for key in charts:M.all_layers[key]=M.dress(key,combat,True)
    basis.coat=basis.Section(['Coat','Tunic']);basis.cape=basis.Section(['Mantle'])
    basis.underlays();basis.face_insert();M.fingers();armour.gauntlets()
    wraps();patchwork(combat)
    leather.boots(1);leather.boots(-1)
    if combat:
        basis.quilt()
        lamella.drape()
        leather.belt(True)
    front,back=leather.case()
    leather.sling(front,back,combat)
    M.export(mode)
