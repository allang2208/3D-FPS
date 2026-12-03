"""Longitudinal art map shared by Red Ridge R14's editable shell and PBR bake."""
import numpy as np


RECEIVER_JOIN = -.077
CAP_TIP = -.52030
LENGTH_FACTOR = 1.40
EXTRA = (RECEIVER_JOIN - CAP_TIP) * (LENGTH_FACTOR - 1.)
# The planar skins absorb the extra length. The cap, the copper seam with
# its original rake, and both sculpted sight seats keep their own shapes.
PANELS = ((-.469, -.367, .415), (-.309, -.203, .585))
EASE = .10


def progression(y, start, end):
    t = np.clip((np.asarray(y)-start)/(end-start), 0., 1.)
    return np.where(t < EASE, t*t/(2*EASE),
                    np.where(t > 1-EASE, 1-EASE-(1-t)**2/(2*EASE),
                             t-EASE*.5))/(1-EASE)


def long_y(y):
    y = np.asarray(y)
    shift = sum(weight*(1-progression(y, a, b)) for a,b,weight in PANELS)
    return y - EXTRA*shift


def longitudinal_scale(y):
    y = np.asarray(y)
    scale = np.ones_like(y, dtype=float)
    for a,b,weight in PANELS:
        t=(y-a)/(b-a)
        slope=np.clip(np.minimum(t,1-t)/EASE,0,1)/((b-a)*(1-EASE))
        scale += EXTRA*weight*slope
    return scale
