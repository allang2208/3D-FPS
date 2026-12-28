"""R3 surface corrections. Apply to all CAD rings before evaluation, keeping corresponding UV IDs."""
from form import *
def smooth(a):
    q=np.clip(a,0,1);return q*q*(3-2*q)
def refine(p):
    v=p['v'];x,y,z=v.T
    num=int(p['name'][:2])
    if p['bone']=='tag_stock_attach':
        a=smooth((x-831)/142)
        # Softer oval shoulder and rolled heel. Relief and fine wire follow the same field.
        r=(z+27.)/57.6
        y*=1.-a*(.19*r*r+.21*np.abs(r)**5)
        x+=a*(4.2+.127*(z+27.7))
    if p['bone']=='tag_guard_attach':
        y*=1.-.082*smooth((z-33.)/29.)
    if num==12:
        # Carry the sculpted dark backing all the way across the lower decorative roundel.
        z-=smooth((x-538)/34.)*smooth((67-z)/12.)*17.
        y*=1.-.41*smooth((z-66)/16.)
    if num==8:
        pairs={2:(1,75.1),101:(100.8,147.8),181:(173.6,220.6),259:(246.45,293.45),339:(319.3,387),417:(387,466),498:(466,567)}
        a,b=pairs[round(x.min())]
        x[:]=a+(x-x.min())/np.ptp(x)*(b-a)
    if num==4:
        z+=np.where(z>57,-.18,.18)
    if num==7:
        a,b={0:(0,62),100:(87,135),177:(160,208),251:(233,281),320:(306,336)}[round(x.min())]
        x[:]=a+(x-x.min())/np.ptp(x)*(b-a)
    if num==20:
        # Bring the visible curve closer to the original finger plane without moving its parent.
        x+=9.5*smooth((22.6-z)/12.)+2.5*smooth((660.-x)/8)
        x-=2.6*smooth((8-z)/8.)
    if num==17:
        z+=smooth((x-665.)/14.)*(.83+(z-76.)*.32)
        x-=3.*smooth((x-658)/25)
    if num in (13,16):
        y*=1.-.40*smooth((z-66)/12.)
    if num==14:
        # A slightly larger rim at the junction, leaving the carved medallion in front.
        z+=(z-42.3)*.007
if __name__=='__main__':
    src=WORK.parent/'R2'/'parts.pkl'
    parts.extend(pickle.load(src.open('rb')))
    for p in parts:refine(p)
    export()
