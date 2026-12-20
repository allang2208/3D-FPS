"""Weathering on the actual folded mesh in cm. Compiled with the base bake's noise and scalar functions."""
@njit
def mineral_weather(x,y,z,u,v,w,ao,seed,k,nz,loss,src):
    r,g,b,h,rough,metal,occ=src[:7]
    soft=val(.038*x+3.,.038*y-7.,.03*z)
    knee=val(.134*x+.32*soft,.134*y-.18*soft,.096*z)
    cloud=val(.30*x+.71*knee,.30*y,.37*z+.22*soft)
    cellular=val(.84*x+.32*cloud,.84*y,.87*z-.36*knee)
    sand=val(2.33*x,2.33*y,2.3*z)
    fiber=val(3.79*x,3.79*y,4.12*z)
    grain=val(6.63*x,6.63*y,6.63*z)
    up=sm(.21,.91,nz)
    shadow=sat(.91*(1.-ao)+.49*(1.-sm(.24,.61,w)))
    exposed=sm(.5,.88,w)*(1.-shadow)
    # Capillary wetting above the floor and a separate raised bed below the taper.
    low=1.-sm(0.,65.,z+18.*soft+7.2*knee+3.4*cloud)
    bed=1.-sm(3.,28.,abs(z-64.+4.*knee+1.8*cloud))
    sill=sm(0.,1.,1.-abs(z-145.)/8.)*(1.-sm(30.,42.,abs(x)))
    drips=val(x*.18+.16*knee,y*.16+.14*knee,z*.009+5.)
    drips2=val(x*.51+.21*cloud,y*.56-.15*knee,z*.025)
    runoff=sm(.24,.81,.65*drips+.41*drips2+.19*soft+.13*sand)
    # Run-off below corner bronzes, pins and triangle brackets, cut short by the projecting mouldings.
    bevel=.128*(98.-.148*(z-66.))+1.6
    span=98.-.148*(z-66.)
    channel=1.-sm(.4,10.,abs(abs(x)-(span-bevel-3.8)+1.24*knee))
    channel*=sm(67.,78.,z)*(1.-sm(495.,575.,z))*sm(.53,.91,abs(y)/max(1.,.815*span))
    bolt=(1.-sm(5.,18.,abs(y)+cloud*2.4))*sm(154.,234.,z)*(1.-sm(313.,325.,z))*sm(.74,.91,abs(x)/max(1.,span))
    rootShade=sm(.05,.77,1.-ao)
    damp=sat(.39*low+.24*bed+.26*shadow+.15*up+.11*sill+.32*runoff+.15*knee)
    dryFade=1.-sm(55.,223.,z)
    oxide=sat((.21+.69*runoff+.092*drips2+.14*sand)*(channel*.72+bolt*.55))
    # A warm old limestone skin behind the pale fresh edge. Rust and lime bloom occupy different runs.
    bruise=sat(.46*loss+.21*exposed+.12*cloud+.12*sand)
    pale=sm(.27,.70,loss+.14*cellular+.13*sand)
    chalk=sm(.33,.79,.62*drips+.39*cloud+.26*sand)*(.32+.68*up)
    water=sm(.22,.84,damp+.083*cellular)
    scab=sm(.28,.81,.48*knee+.43*cloud+.25*cellular+.31*sand+.13*grain)
    wear=sat(.62*exposed+.74*pale+.21*bruise+.14*scab)
    stained=(1.-.265*water-.155*runoff-.114*rootShade-.107*scab)*(1.+.04*cloud+.027*sand)
    r=r*stained+chalk*15.+wear*10.+8.*runoff
    g=g*stained+chalk*15.+wear*9.+3.*runoff
    b=b*stained+chalk*13.+wear*7.-3.*runoff
    r=lerp(r,50.+knee*15.,oxide*.63)
    g=lerp(g,73.+cloud*13.,oxide*.63)
    b=lerp(b,58.+cloud*9.,oxide*.63)
    # Lichen crust with a pale scalloped edge broken into colonies, independent of living damp moss.
    liver=.43*soft+.26*knee+.36*cloud+.25*cellular+.17*sand+.15*fiber+.10*shadow
    outline=sm(.364,.42,liver)*(1.-sm(.435,.489,liver))
    island=sm(.39,.54,liver)
    coverage=sat(.53*outline+.51*island+.11*scab)*(.56+.37*dryFade)
    col=115.+23.*cellular+17.*sand+17.*fiber
    r=lerp(r,.92*col+14.*outline,coverage)
    g=lerp(g,.96*col+11.*outline,coverage)
    b=lerp(b,.72*col+7.*outline,coverage)
    h+=.033*chalk+.018*fiber+.066*coverage+.023*outline-.044*scab-.025*wear
    rough=lerp(rough,.79,coverage)-.145*water-.064*wear+.066*pale
    # Growth favours concavities and the wind-sheltered rear. Keep legible dry patches.
    food=.36*low+.24*bed+.27*shadow+.235*up+.13*dryFade+.18*sill+.12*water
    food+=.21*soft+.21*knee+.15*cloud+.109*cellular+.062*sand+.04*fiber
    food+=.065*sm(-95.,79.,y)-.15*wear-.205*sm(150.,345.,z)
    growth=sm(.51,.74,food)
    if k==9 or k==6:
        growth=1.
    # Moss filaments, yellow-green tips, nearly black damp peat. Normals use metric sampling.
    tuft=sat(.51+.27*cloud+.31*cellular+.33*sand+.21*fiber+.14*grain)
    tip=sm(.60,.93,tuft)*(.51+.49*up)
    shade=.70+.26*ao+.14*up+.08*soft+.13*w
    if k==6:
        shade+=.11;tip=max(tip,.41)
    r=lerp(r,(37.+42.*tuft+18.*tip+7.*knee)*shade,growth)
    g=lerp(g,(44.+48.*tuft+16.*tip+7.*cloud)*shade,growth)
    b=lerp(b,(22.+24.*tuft+6.*tip+3.*knee)*shade,growth)
    hm=.055+.093*cloud+.102*cellular+.082*sand+.047*fiber+.026*grain+.083*tuft
    h=lerp(h,hm,growth)
    rough=lerp(rough,.875-.125*water+.044*sand,growth)
    occ=lerp(occ,ao*(.65+.33*tuft),growth)
    return r,g,b,h,sat(rough),0.,sat(occ),0.,0.,0.,1.,0.,0.,growth,water,wear
@njit
def metal_weather(x,y,z,u,v,w,ao,seed,k,nz,loss,src):
    r,g,b,h,rough,metal,occ=src[:7]
    q=val(x*.088+7.,y*.088,z*.085)
    f=val(x*.31+q*.41,y*.31,z*.28)
    d=val(x*1.17+f*.26,y*1.21,z*1.14)
    m=val(x*3.25,y*3.25,z*3.25)
    p=val(x*6.61,y*6.61,z*6.61)
    local=val(.51*x+.13*q,.51*y+.12*f,z*.05)
    leach=sm(.13,.73,.77*local+.32*f+.19*m)*(1.-sm(.21,.82,nz))
    shield=sat(.82*(1.-ao)+.66*(1.-sm(.15,.69,w)))
    edge=sat(sm(.56,.9,w)*(.6+.47*ao)+.63*loss)
    damp=sat(.11+.34*shield+.41*leach+.23*sm(.21,.9,nz)+.22*f+.12*m)
    spot=.19*q+.25*f+.21*d+.12*m+.103*p
    pat=sm(.29,.65,.29+spot+.24*shield+.28*damp-.337*edge)
    polish=sat((.26+.29*edge+.48*loss+.33*d-.13*local)*(.35+.79*edge)*(1.-pat*.88))
    # A minute band of old parallel abrasion at the engraved circumference, not painted rings.
    rad=sqrt(x*x+(z-432.)**2)
    if k==24:
        scratch=sm(.80,.96,cos(rad*18.+.54*d+f*.5))*sm(.13,.64,m+.53*q)
        polish=sat(polish+.43*scratch)
        h-=.012*scratch
    # Rivet corrosion, sparse pitting and old black cuprite under the blue-green crust.
    pores=sm(.57,.94,.67*d+.49*m+.29*p-.11*edge)
    deep=sat((.42*shield+.136*leach+.33*pores+.12*q))
    r=r*(1.-deep*.74);g=g*(1.-deep*.82);b=b*(1.-deep*.81)
    r=lerp(r,185.+15.*p,polish*.66);g=lerp(g,134.+15.*m,polish*.66);b=lerp(b,74.+8.*p,polish*.66)
    l=.74+.16*f+.19*d+.16*m+.14*p+.16*nz
    r=lerp(r,47.*l,pat*.89)
    g=lerp(g,86.*l,pat*.89)
    b=lerp(b,72.*l,pat*.89)
    rough=sat(lerp(rough,.73+.06*m,pat)+.086*pores-.127*polish-.076*damp)
    metal=sat(lerp(metal,.965,polish)-.61*pat-.25*pores)
    h+=.026*pat+.014*m+.009*p-.065*pores-.027*loss
    occ=sat(occ*(1.-.23*pores-.07*deep))
    return r,g,b,h,max(.217,rough),metal,occ,0.,0.,0.,1.,0.,0.,pat,damp,polish
