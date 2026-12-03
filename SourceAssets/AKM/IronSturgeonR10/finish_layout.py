"""Atlas charts shared by the Blender exterior and the PBR bake."""
NOSE = -.519
JOIN = -.077
SIDE = (.016, .610, .645, .982)
CROWN = (.016, .610, .562, .621)


def chart(rect, s, t):
    left, right, bottom, top = rect
    return left + (right-left)*s, bottom + (top-bottom)*t
