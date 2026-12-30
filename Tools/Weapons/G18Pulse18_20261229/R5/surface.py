"""Per-face smooth regions for the R5 shared game material."""
import numpy as np
from design import PARTS
from R4.surface import finish as previous_finish
zone=np.array([{'Original':0,'Lacquer':1,'TopBand':2,'Control':3}[p['finish_zone']]for p in PARTS],np.uint8)
def weight(tags,Y):
    return np.where(zone[tags]==2,np.clip((241.-Y)/9.,0,1),(zone[tags]!=0).astype('f'))
def finish(X,Y,D,norm,mid,base,keys,idx,reg,ink,tags,ao,g,f,p):
    rgb,r,m,h,edge=previous_finish(X,Y,D,norm,mid,base,keys,idx,reg,ink,tags,ao,g,f,p)
    z=zone[tags];smooth=weight(tags,Y)
    gloss=base[:,3]/255.
    gloss=np.where(base[:,4]==255,.222,.235)
    def select(*labels):return np.isin(mid,[keys.index(s)for s in labels])
    gloss[select('slate','white','signal','aqua','stencil','amber')]=.187
    gloss[select('beadblast','WornPVD','tempered','cast')]=.214
    gloss[select('nickel','glint','machined','spec','steel')]=.185
    gloss[select('gunmetal','pillar','crown','fog')]=.237
    gloss[select('vapor','prism','blackglass','led','lensdot','light')]=.147
    gloss[select('gasket','pit','shadow','void','cut')]=.395
    gloss[z==2]=.28
    gloss[z==3]=base[z==3,3]/255.
    target=base[:,:3]*(.69+.31*ao[:,None])
    # The same pigment and ink remain visible, with no sprayed roughness or painted bump.
    rgb=rgb*(1.-smooth[:,None])+target*smooth[:,None]
    r=r*(1.-smooth)+255.*gloss*smooth
    h=h*(1.-smooth)+.5*smooth
    return rgb,r,m,h,edge*(1.-smooth)
