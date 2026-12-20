"""Bake low-cost far branch cutouts by projecting the same donor sprigs at three angles."""
from pathlib import Path
import sys,numpy as np,math,json,cv2
from PIL import Image
src=Path(sys.argv[1]);maps=src/'Maps'
leaves=json.loads((src/'Oak/leaf_templates.json').read_text())['templates']
base=np.array(Image.open(maps/'T_CR_Oak_BC.png'));H,W=base.shape[:2]
rows,cols=3,4;w=h=256;S=3
atlas=np.zeros((rows*h,cols*w,4),dtype='uint8');table=[]
for col,item in enumerate(leaves):
    views=[]
    for row in range(rows):
        ang=math.pi*row/rows
        across=np.array([math.cos(ang),math.sin(ang),0.])
        normal=np.cross(across,[0,0,1.])
        F=np.column_stack([across,[0,0,1.],normal])
        pts=np.array(item['anchors'])@F
        q=np.array([a[0] for a in item['leaves']])@F
        full=np.concatenate([q.reshape((-1,3)),pts],0)
        mi=full.min(0)[:2]-.006;ma=full.max(0)[:2]+.006
        def project(x):return ((x[...,:2]-mi)/(ma-mi)*.965+.0175)*S*w
        c=np.zeros((S*h,S*w,4),dtype='uint8')
        for a,b in item['edges']:
            p=project(pts[[a,b]]).astype('i')
            cv2.line(c,p[0],p[1],(54,43,29,255),width:=4)
        for k in np.argsort(q[:,:,2].mean(1)):
            uv=np.array(item['leaves'][k][1])*[W,-H]+[0,H]
            xy=project(q[k])
            for f in [[0,3,4],[0,4,1],[1,4,5],[1,5,2]]:
                xp=xy[f].astype('f'); x,y,dx,dy=cv2.boundingRect(xp)
                if dx*dy<3:continue
                tr=cv2.getAffineTransform(uv[f].astype('f'),xp-[np.float32(x),np.float32(y)])
                z=cv2.warpAffine(base,tr,(dx,dy),flags=cv2.INTER_LINEAR)
                mask=cv2.fillConvexPoly(np.zeros((dy,dx),'uint8'),(xp-[x,y]).round().astype('i'),1)
                m=(z[:,:,3]>122)&(mask!=0)
                c[y:y+dy,x:x+dx][m]=z[m]
        _,i=cv2.distanceTransformWithLabels((c[:,:,3]==0).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        c[:,:,:3]=c[c[:,:,3]>0,:3][i-1]
        t=cv2.resize(c,(w,h),interpolation=cv2.INTER_AREA)
        atlas[(rows-row-1)*h:(rows-row)*h,col*w:(col+1)*w]=t[::-1]
        views.append([*(mi-(ma-mi)*(.0175/.965)),*(ma+(ma-mi)*(.0175/.965))])
    table.append(views)
Image.fromarray(atlas).save(maps/'T_CR_Spray_BC.png')
(src/'Oak/proxy.json').write_text(json.dumps(table))
