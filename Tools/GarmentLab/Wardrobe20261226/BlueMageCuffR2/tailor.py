"""Shorten only the sewn supporting shell behind the rolled cuff. No asset writes here."""
import math

# Heights in units of elbow-to-wrist length. The earlier universal lining
# ended beyond the hand joint, leaving a dark cap inside the moving palm.
HEIGHTS = [-.125,-.10,-.055,.012,.075,.15,.25,.38,.52,.67,.81,.9,.965,1.01,1.057,1.078]
TAIL = [.603,.664,.707,.742,.766,.781,.789]
RADII = [.976,.944,.912,.826,.672,.494,.60]

def fitted(data,turnbacks=None):
    pos, normals = data['positions'], data['normals']
    offset=0
    ends={}
    for joint, panel in data['transfer'].items():
        n,rows = panel['segments'],panel['rings']
        stride = n+1
        cap = offset+stride*rows
        if joint.startswith('lowerarm_'):
            if data['style']!='Twill' or rows!=len(HEIGHTS):
                raise ValueError('Unexpected blue robe underlayer '+joint)
            axis = [(b-a)/(HEIGHTS[-1]-HEIGHTS[0]) for a,b in zip(pos[cap],pos[cap+1])]
            length = math.sqrt(sum(x*x for x in axis))
            # The blue cut keeps its original stations. Other cuts locate
            # the end behind their own trim, then redistribute the taper.
            end=turnbacks[joint] if turnbacks else TAIL[-1]
            if not HEIGHTS[8]<end<1:raise ValueError('Invalid return '+joint)
            heights=[HEIGHTS[8]+(t-HEIGHTS[8])*(end-HEIGHTS[8])/(TAIL[-1]-HEIGHTS[8]) for t in TAIL] if turnbacks else TAIL
            def at(h):
                return [p+(h-HEIGHTS[0])*d for p,d in zip(pos[cap],axis)]
            for row, (h,r) in enumerate(zip(heights,RADII),9):
                before,now=at(HEIGHTS[row]),at(h)
                for i in range(stride):
                    vid=offset+row*stride+i
                    pos[vid]=[p+r*(q-a) for p,q,a in zip(now,pos[vid],before)]
                    if row>=10:
                        data['weights'][vid]=[[joint,1.]]
            # Keep the closed turnback, smooth through the UV seam. Lining
            # uses the same neutral reference space as the live skin.
            pos[cap+1]=at(end)
            data['weights'][cap+1]=[[joint,1.]]
            for row in range(8,rows):
                for i in range(stride):
                    p=offset+row*stride
                    def diff(a,b):
                        return [x-y for x,y in zip(pos[a],pos[b])]
                    u=diff(p+(i+1)%n,p+(i+n-1)%n)
                    v=diff(p+stride+i if row<rows-1 else p+i,p-stride+i)
                    normal=[u[(k+1)%3]*v[(k+2)%3]-u[(k+2)%3]*v[(k+1)%3] for k in range(3)]
                    size=math.sqrt(sum(x*x for x in normal))
                    if size<1.e-7: raise ValueError('Collapsed turnback')
                    normals[p+i]=[x/size for x in normal]
            ends[joint]=dict(old_beyond_wrist_cm=length*(HEIGHTS[-1]-1),new_inside_cm=length*(1-end))
        offset=cap+2
    if offset!=len(pos) or not ends:raise ValueError('Incomplete lining layout')
    return ends
