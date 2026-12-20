"""Mechanical charting, reusing the shared maximal rectangle packer and nested cut-out layout."""
import sys,json
from pathlib import Path
rl=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
sys.path.insert(0,str(rl))
text=(rl/'atlas.py').read_text(encoding='utf-8-sig')
text=text.replace("def unit(a):","cylinders=json.loads((tmp/'axis.json').read_text())\ndef unit(a):")
i=text.index('        scale=1.0')
j=text.index('        if lathe and',i)
text=text[:i]+'''        scale=1.
        if label.startswith(('Side escutcheon','Sun • dark','Sun • core','Key • plaque','Glass','Press • pad','Zero wheel • satin','Aurum','Plunger • face')):scale=1.62
        if label.startswith(('Bridge • carrier','Bridge • gold','Tail shield')):scale=.81
        if label.startswith(('Isolation','Lower gilt','Seam','Closed floor','Housing','Heel • seam','Saddle • base','Bridge • receiver','Press • seal','Lens • gold aperture')):scale=.47
        if label.startswith(('Emitter point','Sun • non','Long needle','Sunlit')):scale=1.75
        if lathe and lathe[0]==-3:
            # Develop the relief front and each shoulder as a graduated, nested silhouette.
            count=int(lathe[1]);a=F[ids]-F[ids].min()
            face=V[:,:,[0,2]];centre=P[F[ids].min():F[ids].min()+count][:,[0,2]].mean(0)
            layers=a//count;underside=layers.max(1)==0
            weights=np.array([1.53,1.31,1.13,.94])[layers]
            q=(face-centre)*weights[:,:,None]
            for sub,importance in [(~underside,1.52),(underside,.27)]:
                flat=align(q[sub])
                if np.linalg.det(flat[0,1:]-flat[0,:1])<0:flat[:,:,0]*=-1
                add(ids[sub],flat,importance)
            continue
'''+text[j:]
i=text.index('        elif (9<=i<=43');j=text.index('            other=',i)
text=text[:i]+'''        elif label in cylinders:
            ax=cylinders[label]
'''+text[j:]
i=text.index('            if len(a)>8');j=text.index('            add(a,q,scale*factor)',i)
text=text[:i]+'''            if len(a)>5:
                normal=unit(per_face(P[F[a]]).sum(0))
                if label.startswith('Faceted sealed') and (abs(normal[1])>.98 or abs(normal[0])>.98):factor=.37
                if label.startswith('Bridge •') and abs(normal[2])>.96:factor=.29
                if label.startswith(('Side escutcheon','Sun •','Key • plaque','Micro recess')) and normal[1]*P[F[a]].mean((0,1))[1]<-9.:factor=.23
                if label.startswith(('Zero wheel','Press •','Cap •','Grip rib')) and normal[2]<-.8:factor=.22
                if label.startswith(('Plunger','Wheel •','Tail key')) and normal[0]<-.8:factor=.26
                if label.startswith('Glass') and normal[0]>.8:factor=.25
'''+text[j:]
text=text.replace('3864,6,len(f)','3864,5,len(f)').replace("'gutter_each_px':6","'gutter_each_px':5")
exec(compile(text,str(rl/'atlas.py'),'exec'))
