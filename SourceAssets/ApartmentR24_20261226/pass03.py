from marine import *
from atmosphere import air
def apply(w,lookup):
    return dict(fog=air(lookup),water=ocean(lookup,'C',.00138,.0136,source='Tide.hlsl'))
