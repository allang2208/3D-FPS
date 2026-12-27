from outside import *
from atmosphere import air
def apply(w,lookup):
    shells=west(lookup)
    mist=air(lookup,1.54,1.16,1.19)
    cube=rebake(w,lookup,'D')
    return dict(shells=shells,air=mist,ocean=ocean(lookup,'D',.00151,.0129,cube,'Crosswind.hlsl'))
