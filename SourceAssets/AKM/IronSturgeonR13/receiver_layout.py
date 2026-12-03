"""Pixel-registered charts shared by the CPython bake and Blender UV authoring."""
from math import floor
from pathlib import Path
import runpy

R10 = runpy.run_path(str(Path(__file__).resolve().parents[1] / "IronSturgeonR10/finish_layout.py"))
SIDE, CROWN, NOSE, JOIN = (R10[key] for key in ("SIDE", "CROWN", "NOSE", "JOIN"))
W, H = 4096, 2048
HEM = -.001029876
HEIGHT = .085582
BREADTH = .063515
END = .151
Z_MIN, Z_MAX = -.0035, .0865
X_MIN, X_MAX = -.0345, .0345


def receiver_u(y):
    # Offset the old chart by a whole number of texels. Both projections then
    # sample an identical texel grid on either side of the model's split.
    return SIDE[1] - 196 / W + (y-JOIN)*(SIDE[1]-SIDE[0])/(JOIN-NOSE)


def side_v(z):
    return SIDE[2] - 1024 / H + (z-HEM)*(SIDE[3]-SIDE[2])/HEIGHT


def crown_v(x):
    return CROWN[2] - 1092 / H + (.5+x/BREADTH)*(CROWN[3]-CROWN[2])


REAR_SIDE = (receiver_u(JOIN), receiver_u(END), side_v(Z_MIN), side_v(Z_MAX))
REAR_CROWN = (receiver_u(JOIN), receiver_u(END), crown_v(X_MIN), crown_v(X_MAX))


def sight_chart(s0, s1, t0, t1, left, bottom):
    u0, u1, v0, v1 = SIDE
    src = (u0+s0*(u1-u0), u0+s1*(u1-u0), v0+t0*(v1-v0), v0+t1*(v1-v0))
    return src, (left-floor(src[0]*W), bottom-floor(src[2]*H))


# Each translated R11 swatch keeps the original texel lattice and filter gutter.
SIGHTS = {
    "graphite": sight_chart(.07, .23, .58, .82, 3640, 245),
    "twill": sight_chart(.716, .796, .33, .49, 3640, 456),
    "wine": sight_chart(.527, .582, .80, .88, 3640, 615),
}
