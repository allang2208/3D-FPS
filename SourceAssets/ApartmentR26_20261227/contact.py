"""Generate geometry-specific edge and handling fields directly on the low-poly mesh. UE centimetres."""
from math import sin,cos,hypot,exp,pi
from palette import FIN
def sat(t):return min(1.,max(0.,t))
def gauss(z,r):return exp(-min(40.,(z/r)**2))
def touch(key,mat,p):
    # Vertex samples, deliberately independent of the camera. Reduce glaze in recesses.
    x,y,z=p.x*100.,-p.y*100.,p.z*100.
    base=.17
    if key.startswith('Cane'):
        handle=max(gauss(z-97,9),gauss(z-90,7))
        boss=max(gauss(z-59.,3.6),gauss(z-53.,3.1))
        if mat in ('Walnut','Leather','Saddle'):base=.29+.6*handle+.26*boss
        elif mat in ('RainBlue','CopperRain','Trim','EdgeTape'):base=.155+.45*boss+.29*gauss(z-49.,1.76)
        elif mat in ('Nickel','Steel','Bronze','Champagne','NickelWorn'):base=.3+.53*handle+.49*boss+.32*gauss(z-49,2)
        else:base=.14+.39*gauss(z-48.,2.5)+.27*gauss(z-5.,3.6)
    elif key in ('Selector','Joint'):
        pull=gauss(abs(x)-54.,14.2)*gauss(z-130.,5.9)
        base=.139+.72*pull+.68*gauss(x,5.)*gauss(z-47.,4.)+.29*gauss(abs(x)-54.,4.)*gauss(z-174.,14.)
        if mat in ('Chrome','Steel','Titanium'):base+=.19
    elif key in ('Weights','Free'):
        base=.161+.66*gauss(y,8.)+.24*gauss(abs(y)-15.7,2.5)+.38*(mat=='Knurl')
        if z<14.:base=.34
    elif key in ('BenchWorks','Couch','Training'):
        base=.36+.33*gauss(y+29,15.)+.47*gauss(x,13.)*gauss(z-50.,13.)
    elif key in ('Flywheel','Ergo'):
        base=.168+.56*gauss(y+17.,13.)*gauss(z-27.,15.)+.76*gauss(y+5,8)*gauss(z-51,4)+.43*gauss(z-27.,2)
    elif key in ('Stride','Run'):
        base=.1+.81*gauss(y+22.,15.)*gauss(z-113.,10.)+.52*gauss(z-30.,3.4)+.14*gauss(z-16.,7.)
    elif key in ('Exercise','Kit'):
        base=.165+.4*gauss(z-16.,7.)+.35*gauss(z-45.,25.)
    elif key in ('HallTable','Arrival'):
        base=.13+.39*gauss(y+1743.,19.)+.26*gauss(z-102.,4.)+.29*gauss(z-114.,2.)
    elif key in ('Cup','CoffeeService','PlaceSettings','Service'):base=.21+.51*gauss(z-4,4.6)+.256*gauss(z-10.,1.8)
    elif key in ('Bside','Dawn','Reading','Lounge','Table','Tea','Clock'):base=.16+.59*(mat in ['Bronze','Graphite','Black','Leather','Nickel','Saddle'])
    elif key in ('ConsoleLife','Studio','KitchenShelf','Cooking','BenchLife','Triptych','Planter','Season','Laundry','Vanity','VanityInsert','LoungeTree'):
        base=.15+.27*(mat in ('Bronze','Walnut','Black','Tan','Nickel'))+.21*(mat in ('Ink','Clay','Chalk','Celadon'))
    if mat in ('Forest','Jade','Fern','Paper','Seam','Stitch'):base*=.18
    return sat(base*(.92+.113*cos(x*.213+y*.321-z*.098)))
def fields(mesh,key,orig):
    # Edge angle and aperture width. Per triangle bevel bias leaves large sheet faces clean.
    n=len(mesh.vertices)
    from array import array
    score=array('f',[0.])*n
    inc={}
    for p in mesh.polygons:
        for l in p.loop_indices:
            q=mesh.loops[l].edge_index
            if q in inc:
                other=mesh.polygons[inc[q]]
                dot=p.normal.dot(other.normal)
                if dot<.974:
                    v0,v1=mesh.edges[q].vertices
                    w=sat((.98-dot)*1.5)
                    score[v0]=max(score[v0],w);score[v1]=max(score[v1],w)
            else:inc[q]=p.index
    w=mesh.uv_layers.new(name='WearAndTouch',do_init=False)
    for f in mesh.polygons:
        tag=orig[f.material_index]
        small=sat(1.-f.area*1850)
        for j,l in enumerate(f.loop_indices):
            idx=mesh.loops[l].vertex_index;pt=mesh.vertices[idx].co
            intensity=score[idx]*(.128+.68*small)
            w.data[l].uv=(.036+intensity+.009*(j==1),.966-.90*touch(key,tag,pt)-.011*(j==2))
