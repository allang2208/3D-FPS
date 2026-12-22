"""BriarHood R6 (v2) 60 Hz beat charts (zero-based samples, inclusive of end pose).
Upgrades AttackClip and AttackFlurry:
  - Arms extend dramatically outward/forward at both wide windup & impact (+26..30 cm blade tip reach vs R5)
  - Huge shear opening sweep (-20.5 deg on Clip, -17.5..-22.0 deg on Flurry = 65..69 deg jaw gape!)
  - Tighter closed blade angle (CLOSE_R6 = 16.0 deg vs R5 12.82 deg; ~1.45 cm clean glove gap, zero clip)
  - Faster strike speed & heavier snap/hit-stop punch (Clip 64f / impact f24 = 0.40s; Flurry 128f / impacts 22,34,52,64,89)
AttackRush stays 100% identical to R5.
"""
from combat_r4 import *
from beats_r5 import profile

CLOSE_R6 = 16.00
RANGES = {'AttackClip': 64, 'AttackRush': 144, 'AttackFlurry': 128}
IMPACTS = {'AttackClip': [24], 'AttackRush': [], 'AttackFlurry': [22, 34, 52, 64, 89]}


def poses(name, rig):
    if name == 'AttackRush':
        from beats_r5 import poses as poses_r5
        return poses_r5(name, rig)

    count = RANGES[name]
    t = np.arange(count + 1)
    home = [*rig.offset, *R.from_matrix(rig.r0['shears']).as_euler('YXZ', degrees=True), -2.03677]
    z = [0] * 8

    # body columns: [frame, hip_x, hip_y, hip_z, hip_pitch, thorax_pitch, gaze_pitch, yaw, lat_tilt]
    # prop columns: [frame, handle_x, handle_y, handle_z, yaw, pitch, bank, opening]
    #   opening < 0 = WIDE OPEN jaws (-20.5..-22.0 deg -> 66..69 deg blade V!);
    #   opening > 0 = CLOSED blades (CLOSE_R6 = +16.00 deg -> tight merged spear!)
    if name == 'AttackClip':
        # 64 frames (1.07 s): coiled wide windup (0..19), explosive 4-frame whip lunge (20..24),
        # heavy 3-frame hit-stop crunch (24..27), forceful recoil (27..34), crisp reset (34..64).
        b = [
            [0, *z],
            [5, -2, -5, -4, 4, 5, 1, 6, -2],
            [11, -7, -11, -12, -1, -5, -5, 16, -5],
            [17, -10, -14, -17, -5, -13, -8, 22, -7],
            [20, -9, -15, -14, 0, -10, -7, 20, -6],
            [22, -2, -17, 2, 14, 6, 0, 8, -2],
            [23, 2, -19, 17, 20, 23, 4, 0, 2],
            [24, 5, -20, 28, 23, 34, 7, -4, 4],
            [27, 6, -19, 30, 22, 36, 9, -5, 4],
            [33, 3, -13, 21, 14, 21, 1, -4, 2],
            [38, 4, -14, 20, 14, 22, 3, -4, 2],
            [48, 1, -9, 9, 6, 8, -1, -2, -2],
            [56, -1, 1, -2, -1, -2, -1, 3, -1],
            [64, *z],
        ]
        p = [
            [0, *home],
            [5, 4, -42, 44, 8, 52, -14, -4.0],
            [11, 6, -21, 44, 14, 48, -21, -15.0],
            [17, 5, -14, 45, 11, 50, -19, -20.5],
            [20, 4, -14, 46, 8, 53, -16, -21.0],
            [22, 2, -15, 51, 3, 68, -10, -15.5],
            [23, 0.5, -15, 55.5, 0, 78, -4, 4.5],
            [24, -0.5, -15, 57.6, -2, 84, -1, CLOSE_R6],
            [26, -1.0, -15.5, 58.0, -3, 86, 0, CLOSE_R6],
            [28, -1.0, -16.5, 56.8, -3, 85, 2, CLOSE_R6],
            [33, -1.5, -20, 46, -5, 72, 5, 5.5],
            [38, -1.0, -22, 47, -4, 74, 4, 4.5],
            [48, -1.0, -25, 42, -1, 57, -6, 0.0],
            [56, 3.0, -43, 47, 6, 44, -15, -3.5],
            [64, *home],
        ]
        feet = [
            [0, *z],
            [10, *z],
            [15, 11, 9, 7, 2, 0, 0, 0, 0],
            [19, 4, 15, 25, 4, 0, 0, 0, 0],
            [22, -10, 4, 46, 6, 15, 0, 6, 0],
            [24, 0, 0, 50, 6, 30, 0, 12, 0],
            [29, 0, 0, 50, 6, 32, 0, 13, 0],
            [40, 0, 0, 50, 6, 7, 0, 2, 0],
            [47, 8, 8, 37, 4, 0, 0, 0, 0],
            [53, 11, 8, 13, 2, 0, 0, 0, 0],
            [58, 0, 0, 0, 0, 0, 0, 0, 0],
            [64, *z],
        ]
    else:
        # AttackFlurry: 128 frames (2.13 s), 5 ferocious wide-arc snaps at [22, 34, 52, 64, 89].
        b = [
            [0, *z],
            [4, -2, -5, -3, 2, 5, 1, 5, -1],
            [10, -6, -9, -9, 0, -4, -4, 14, -5],
            [15, -9, -13, -15, -3, -10, -7, 20, -6],
        ]
        p = [
            [0, *home],
            [5, 3, -40, 43, 8, 52, -13, -3.5],
            [11, 6, -19, 44, 14, 48, -20, -15.0],
        ]
        # (impact_f, recoil_f, side, bank, push_z, lean_pitch, windup_pitch, open_deg, thrust_z)
        beats = [
            (22, 16,  1, -17, 21, 28, 52, -19.0, 56.6),
            (34, 28, -1,  19, 20, 29, 56, -17.5, 56.6),
            (52, 45,  1, -20, 24, 32, 50, -19.5, 57.2),
            (64, 58, -1,  17, 23, 32, 56, -17.8, 57.0),
            (89, 78,  1, -12, 31, 38, 46, -22.0, 58.0),
        ]
        for i, (f, r, s, bank, push, lean, pitch, op_deg, tz) in enumerate(beats):
            hard = i in (0, 2, 4)
            last = (i == 4)
            if i > 0:
                b.append([
                    r, -s * 6, -12 - i, (-10 if last else (-4 if hard else 5)),
                    4 if hard else 10, (-8 if last else (-1 if hard else 11)),
                    -6 if last else (-3 if hard else 0), (21 if last else 16) * s, (-6 if last else -5) * s
                ])
            b.extend([
                [f - 3, -s * 2, -15 - i, push - 14, 15, lean - 17, 0, 8 * s, -3 * s],
                [f + 1, s * 4, -17 - i, push, 22, lean, 7, -4.5 * s, 3.5 * s],
                [f + (3 if last else 2), s * 4, -16 - i, push + (2.5 if last else 1.0), 22, lean + 2.0, 8, -5.0 * s, 3.5 * s],
            ])
            pre = 5 if last else 3
            p.extend([
                [r, s * 5, -15.5, 45.0 if last else 45.5, 11 * s, pitch, bank * 1.12, op_deg * (0.94 if not last else 0.91)],
                [f - pre, s * 4, -14.5, 46.5 if last else 47.0, 9 * s, pitch + 3, bank, op_deg],
                [f - 2, s * 2, -15.0, 51.5, 3 * s, 72 if hard else 75, bank * 0.60, -11.5 if hard else -8.5],
                [f - 1, 0, -15.0, tz - 1.8, -1 * s, 80, bank * 0.35, 5.0],
                [f, -0.8 * s, -15.0, tz, -2.5 * s, 84 if last else 82, bank * 0.28, CLOSE_R6],
                [f + (3 if last else 2), -1.0 * s, -15.5, tz + (0.6 if last else 0.4), -3.0 * s, 86 if last else 83, bank * 0.18, CLOSE_R6],
                [f + (6 if last else 4), -s * 2, -19.0, 46.5, -s * 4, 73, -bank * 0.25, 4.0 if last else -1.0],
            ])
            if i == 1:
                b.extend([[f + 6, -5, -10, 9, 8, 10, 2, 5, 1]])
                p.extend([[f + 6, 3, -17, 45, 7, 56, -8, -10.5]])
            elif i == 3:
                b.extend([
                    [f + 6, -5, -10, 9, 8, 10, 2, 5, 1],
                    [f + 10, -8, -14, -2, 2, 0, -3, 13, -4],
                ])
                p.extend([[f + 6, 3, -17, 45, 7, 55, -8, -12.0]])

        b.extend([
            [97, 4, -17, 22, 16, 25, 2, -6, 3],
            [103, 4, -16, 18, 14, 23, 3, -6, 2],
            [112, -2, -9, 4, 5, 6, -2, 3, 0],
            [121, 0, 1, -2, -1, -3, -1, 1, -1],
            [128, *z],
        ])
        p.extend([
            [99, 0, -20, 46, -2, 74, 1, 4.2],
            [112, 3, -29, 44, 5, 56, -10, -2.5],
            [120, 2, -43, 47, 4, 46, -15, -3.2],
            [128, *home],
        ])
        feet = [
            [0, *z],
            [8, *z],
            [14, 12, 10, 15, 5, 0, 0, 0, 0],
            [19, -8, 2, 38, 6, 9, 0, 4, 0],
            [21, 0, 0, 42, 6, 17, 0, 6, 0],
            [26, 0, 0, 42, 6, 10, 0, 5, 0],
            [30, 0, 0, 42, 6, 14, 8, 11, -3],
            [33, 0, 0, 42, 6, 0, 0, 21, -4],
            [41, 0, 0, 42, 6, 0, 0, 21, -4],
            [47, 8, 7, 36, 7, 0, 0, 21, -4],
            [51, 0, 0, 47, 7, 8, 0, 23, -4],
            [56, 0, 0, 47, 7, 0, 0, 21, -4],
            [72, 0, 0, 47, 7, 0, 0, 21, -4],
            [78, 10, 10, 33, 5, 0, 0, 21, -4],
            [86, 0, 0, 54, 5, 12, 0, 24, -4],
            [98, 0, 0, 54, 5, 0, 0, 20, -4],
            [105, 0, 0, 54, 5, 10, 8, 10, -2],
            [112, 0, 0, 54, 5, 0, 0, 0, 0],
            [119, 10, 9, 18, 1, 0, 0, 0, 0],
            [124, *z],
            [128, *z],
        ]

    body = table(t, b)
    boots = table(t, feet)
    prop = table(t, p)
    return np.column_stack((body, np.zeros((len(t), 5)))), boots, prop
