"""Local-space grip curves evaluated by bake.py. Two hands only."""
def smooth(t,a,b):
    u0=max(0.,min(1.,(t-a)/(b-a)))
    return u0*u0*(3.-2.*u0)

def bell(t,at,w):
    return exp(-((t-at)/w)**2)

def lerp(a,b,k):return a+(b-a)*k

def wrap(i,s,miss):
    side=1 if i else -1
    reach=smooth(s,.135,.655)
    turn=smooth(s,.318,.666)
    move=smooth(s,.70,.976)
    # Open -> broad hooked C -> opposing fingers lock. A caught hand overshoots,
    # eases back by a few degrees, then strains once more before release.
    release=smooth(s,1.764,1.987) if not miss else smooth(s,.735,.937)
    leave=smooth(s,1.826,2.09) if not miss else smooth(s,.76,1.028)
    hook=move*(1.-release)
    held=(smooth(s,.983,1.074)*(1.-release)) if not miss else 0.
    flex=held*(.88+.12*bell(s,1.065,.034)+.12*bell(s,1.29,.097))
    grip=.03*(1.-turn)+.56*hook+.44*flex
    arch=bell(s,.52,.087)
    snap=bell(s,1.04,.055)*held
    press=bell(s,1.29,.076)*held
    forward=-76.+125.*reach-1.8*hook-5.9*held-1.3*press-1.85*snap-70.*leave-side*(1.+.87*hook)
    across=46.+9.7*reach-7.*hook-8.7*held-2.2*press+10.*leave
    height=-32.+8.*reach+5.*arch+12.5*hook-1.6*held-.5*press+side*(1.35+1.4*held)-12.*leave
    sweep=6.+85.*turn+6.*hook-9.*held+1.0*side-56.*leave
    slope=19.+13.*turn-21.*hook-3.*held+1.4*side-14.*leave
    twist=35.-27.*turn+44.*hook-14.*held+side*(1.4+4.*held)
    return (forward,across,height,.559,grip,sweep,slope,twist)

def action(t,miss=False):
    start=t-1.
    dx=290*smooth(t,.452,1.046) if miss else 0.
    hit=0. if miss else smooth(t,.999,1.045)
    # The camera lags the wrists, then bottoms out against a second pull.
    held=hit*(1.-smooth(t,1.758,1.979))
    jolt=hit*bell(t,1.051,.045)
    recoil=hit*bell(t,1.141,.06)
    echo=held*bell(t,1.301,.068)
    wave=sin(start*47.)*exp(-max(0.,start)*9.)*hit
    struggle=held*(.60*sin(start*20.)+.24*sin(start*37.))
    gasp=0. if miss else bell(t,1.876,.048)
    aim=6.8*jolt-3.15*recoil+2.25*held-3.35*echo+.92*struggle+.75*wave-2.4*gasp
    cant=-3.9*jolt+2.15*recoil-1.92*held-1.5*echo+struggle+1.26*wave+1.33*gasp
    view=stage(t,pitch=aim,roll=cant,sway=1.21*wave-.75*held+.56*struggle,
        dip=-9.*jolt-3.9*held+3.4*recoil+4.4*echo+2.2*gasp,
        pull=19.*held+12.*jolt-4.*recoil+7.*echo,side=3.9*jolt-1.5*held+struggle,
        fov=75.-1.1*bell(t,.81,.13)-11.8*held-3.7*jolt+2.15*recoil-3.9*echo+2.*gasp,
        shade=.20*bell(t,.87,.14)+1.09*held+.26*jolt+.20*echo,
        kick=1.65*held+1.4*jolt-.84*recoil+.88*echo+.26*wave+.28*struggle-.46*gasp)
    for i,(a,c,m) in enumerate(hands):
        s=t-.026*i
        m.set_scalar_parameter_value('TimeView',t+.21*i)
        warning=smooth(s,.20,.41)
        release=smooth(s,1.80,2.001) if not miss else smooth(s,.758,.94)
        glow=.87*jolt+.12*echo+.047*held
        alpha=warning*(1.-release)*(.89+.11*smooth(s,.68,.974))
        place(view,i,wrap(i,s,miss),alpha,glow)
    return view

def lerp3(a,b,w):return tuple(lerp(h,k,w) for h,k in zip(a,b))

def near_wrap(i,s,miss):
    # Fixed object scale. The two wrists travel in depth. The left palm
    # leads on the approach but both catch on the original attack clock.
    x,y,z,scale,grip,sweep,slope,twist=original(i,s,miss)
    side=-1 if not i else 1
    advance=smooth(s,.135,.478+.032*i)
    settle=0. if miss else smooth(s,.942,1.092)
    push=smooth(s,.445+.04*i,.931+.02*i)
    # A slow reveal, then a faster pull towards the lens.
    drift=smooth(s,.405,.953)
    turn=smooth(s,.25,.526+.03*i)
    arrest=smooth(s,.815,.999)
    release=smooth(s,1.70,1.947) if not miss else smooth(s,.73,.923)
    stop=bell(s,.777+.025*i,.096)
    depth=-76.+(168.-i*6.)*advance-(29.-5.*i)*drift-(26.-2.*i)*push-4.1*settle
    lateral=46.+(57.-i*6.)*advance-(31.-4.*i)*drift-(26.-i)*push-6.9*settle
    up=-32.+9.*advance+22.*bell(s,.465,.11)+4.*drift+7.*push-1.6*settle
    depth+=side*2.8*push-7.3*stop*(1.-i)
    lateral+=side*1.7*push-6.5*stop*(1.-i)
    up+=side*1.5*push+7.5*stop*(1.-i)
    angle=6.+80.*turn+3.*drift+3.*arrest-6.*settle+1.3*side
    tip=17.+15.*turn-22.*smooth(s,.718,.975)-3.*settle+1.4*side
    roll=33.-24.*turn+43.*smooth(s,.715,.975)-14.*settle+1.5*side
    lead=1.-release
    clamp=smooth(s,1.019,1.155) if not miss else 0.
    amount=lead*(1.-.96*clamp)
    move=lerp3((x,y,z),(depth,lateral,up),amount)
    orient=lerp3((sweep,slope,twist),(angle,tip,roll),amount)
    return (*move,scale,grip,*orient)

def arrive(view,i,p,alpha,flash):
    alpha*=smooth(moment-.026*i,.346,.473)
    base_place(view,i,p,alpha,flash)
