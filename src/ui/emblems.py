"""成长路线徽记：圆形印章式的铜版画线描，意象取自设计第十二篇“视觉意象”。

每枚徽记由外环、点刻内环与中央意象组成。全部为本作原创图样，不复制原著或
他人的美术作品；意象只取途径名称与设计表中的象征。
"""

import math
from collections.abc import Callable

from ui.engraving import Engraving

C = 0.5
TAU = 2 * math.pi
Motif = Callable[[Engraving], None]


def _seal(e: Engraving) -> None:
    e.circle(C, C, 0.48)
    for i in range(48):
        a = TAU * i / 48
        e.dot(C + 0.43 * math.cos(a), C + 0.43 * math.sin(a))


def _eye(e: Engraving, cx: float, cy: float, w: float, h: float, pupil: bool) -> None:
    e.arc(cx, cy + h, w, h * 1.6, math.pi * 1.18, math.pi * 1.82)
    e.arc(cx, cy - h, w, h * 1.6, math.pi * 0.18, math.pi * 0.82)
    e.circle(cx, cy, h * 0.75)
    if pupil:
        e.disc(cx, cy, h * 0.3)


def _star(e: Engraving, cx: float, cy: float, r: float, points: int = 4) -> None:
    for i in range(points):
        a = TAU * i / points
        e.line(cx, cy, cx + r * math.cos(a), cy + r * math.sin(a))


def fool(e: Engraving) -> None:
    _eye(e, C, 0.44, 0.26, 0.09, pupil=False)
    for k in range(3):
        e.wave(0.18, 0.82, 0.64 + k * 0.07, 0.018, 2.5)


def error(e: Engraving) -> None:
    e.arc(C, C, 0.27, 0.27, -1.2, 4.4)
    e.line(0.62, 0.30, 0.73, 0.40)
    e.line(C, C, C, 0.33)
    e.line(C, C, 0.63, 0.57)
    e.arc(0.69, 0.33, 0.06, 0.06, 0, TAU)


def door(e: Engraving) -> None:
    for k, dx in enumerate((-0.09, 0.0, 0.09)):
        x0, x1 = 0.36 + dx, 0.64 + dx
        top = 0.30 + 0.03 * k
        e.polyline(
            [(x0, 0.75), (x0, top + 0.1), (C + dx, top), (x1, top + 0.1), (x1, 0.75)]
        )
    e.line(0.22, 0.75, 0.78, 0.75)


def visionary(e: Engraving) -> None:
    _eye(e, C, C, 0.2, 0.07, pupil=True)
    for r in (0.27, 0.33):
        e.arc(C, C, r, r * 0.6, math.pi * 1.05, math.pi * 1.95)


def sun(e: Engraving) -> None:
    e.circle(C, C, 0.12)
    e.hatch(C, C, 0.1, spacing=0.05)
    for i in range(16):
        a = TAU * i / 16
        inner, outer = (0.16, 0.34) if i % 2 == 0 else (0.16, 0.26)
        e.line(
            C + inner * math.cos(a),
            C + inner * math.sin(a),
            C + outer * math.cos(a),
            C + outer * math.sin(a),
        )


def tyrant(e: Engraving) -> None:
    for k in range(3):
        e.wave(0.16, 0.84, 0.62 + k * 0.07, 0.03, 2)
    e.polyline([(0.56, 0.20), (0.44, 0.40), (0.55, 0.40), (0.42, 0.58)])


def white_tower(e: Engraving) -> None:
    for k in range(5):
        y = 0.72 - k * 0.09
        half = 0.17 - k * 0.025
        e.polyline(
            [(C - half, y), (C + half, y), (C + half, y - 0.07), (C - half, y - 0.07)],
            closed=True,
        )
    e.polyline([(C - 0.05, 0.27), (C, 0.18), (C + 0.05, 0.27)])


def hanged_man(e: Engraving) -> None:
    e.line(0.26, 0.24, 0.74, 0.24)
    e.line(C, 0.24, C, 0.36)
    e.polyline([(C, 0.36), (0.40, 0.62), (0.60, 0.62)], closed=True)
    e.circle(C, 0.69, 0.05)
    e.stipple(0.40, 0.64, 0.60, 0.80, every=4)


def darkness(e: Engraving) -> None:
    e.arc(0.47, C, 0.2, 0.2, math.pi * 0.35, math.pi * 1.65)
    e.arc(0.56, C, 0.16, 0.18, math.pi * 0.42, math.pi * 1.58)
    for x, y in ((0.70, 0.34), (0.76, 0.52), (0.66, 0.66)):
        _star(e, x, y, 0.025)


def death(e: Engraving) -> None:
    e.polyline([(0.36, 0.74), (0.36, 0.34), (0.64, 0.34), (0.64, 0.74)])
    e.line(0.30, 0.34, 0.70, 0.34)
    for k in range(3):
        y = 0.74 + k * 0.035
        e.line(0.32 - k * 0.03, y, 0.68 + k * 0.03, y)
    e.stipple(0.38, 0.36, 0.62, 0.72, every=5)


def twilight_giant(e: Engraving) -> None:
    e.arc(C, 0.62, 0.22, 0.22, math.pi, TAU)
    e.line(0.18, 0.62, 0.82, 0.62)
    e.line(C, 0.22, C, 0.72)
    e.line(0.43, 0.32, 0.57, 0.32)


def demoness(e: Engraving) -> None:
    e.arc(C, 0.45, 0.14, 0.2)
    e.line(C, 0.65, C, 0.78)
    e.wave(0.30, 0.70, 0.45, 0.06, 1.5)


def red_priest(e: Engraving) -> None:
    e.polyline(
        [(C, 0.24), (0.40, 0.50), (0.44, 0.66), (0.56, 0.66), (0.60, 0.50)], closed=True
    )
    e.polyline([(C, 0.40), (0.46, 0.56), (0.54, 0.56)], closed=True)
    e.line(0.28, 0.72, 0.72, 0.72)
    e.line(0.30, 0.30, 0.30, 0.72)
    e.polyline([(0.30, 0.30), (0.40, 0.34), (0.30, 0.38)])


def hermit(e: Engraving) -> None:
    for x, y, r in (
        (0.36, 0.36, 0.035),
        (0.62, 0.32, 0.03),
        (0.68, 0.58, 0.04),
        (0.42, 0.64, 0.03),
        (C, 0.48, 0.05),
    ):
        _star(e, x, y, r, points=8 if r > 0.04 else 4)
    e.polyline([(0.36, 0.36), (C, 0.48), (0.62, 0.32)])
    e.polyline([(C, 0.48), (0.68, 0.58)])
    e.polyline([(C, 0.48), (0.42, 0.64)])


def paragon(e: Engraving) -> None:
    e.circle(C, C, 0.22)
    e.circle(C, C, 0.09)
    for i in range(12):
        a = TAU * i / 12
        e.line(
            C + 0.22 * math.cos(a),
            C + 0.22 * math.sin(a),
            C + 0.28 * math.cos(a),
            C + 0.28 * math.sin(a),
        )
    for i in range(6):
        a = TAU * i / 6
        e.line(
            C + 0.09 * math.cos(a),
            C + 0.09 * math.sin(a),
            C + 0.2 * math.cos(a),
            C + 0.2 * math.sin(a),
        )


def wheel_of_fortune(e: Engraving) -> None:
    e.circle(C, C, 0.26)
    e.circle(C, C, 0.05)
    for i in range(8):
        a = TAU * i / 8 + 0.2
        e.line(
            C + 0.05 * math.cos(a),
            C + 0.05 * math.sin(a),
            C + 0.26 * math.cos(a),
            C + 0.26 * math.sin(a),
        )
    e.arc(C, C, 0.32, 0.32, -0.6, 0.6)
    e.polyline([(C + 0.27, C + 0.17), (C + 0.27, C + 0.2), (C + 0.31, C + 0.2)])


def mother(e: Engraving) -> None:
    e.line(C, 0.78, C, 0.26)
    for k in range(5):
        y = 0.34 + k * 0.08
        e.polyline([(C, y + 0.05), (C - 0.09, y), (C - 0.11, y - 0.04)])
        e.polyline([(C, y + 0.05), (C + 0.09, y), (C + 0.11, y - 0.04)])


def moon(e: Engraving) -> None:
    e.circle(C, 0.44, 0.18)
    e.hatch(C, 0.44, 0.16, spacing=0.07, slant=-1.0)
    for x in (0.44, C, 0.56):
        e.line(x, 0.63, x, 0.70 + (0.04 if x == C else 0.0))
        e.dot(x, 0.75 + (0.04 if x == C else 0.0))


def abyss(e: Engraving) -> None:
    for k in range(5):
        y = 0.28 + k * 0.1
        half = 0.3 - k * 0.055
        e.arc(C, y, half, 0.04, 0, math.pi)
    e.line(C, 0.70, C, 0.80)


def chained(e: Engraving) -> None:
    for k, x in enumerate((0.26, 0.38, 0.50, 0.62, 0.74)):
        if k % 2 == 0:
            e.arc(x, C, 0.075, 0.07)
        else:
            e.arc(x, C, 0.075, 0.03)
    e.line(0.43, 0.38, 0.57, 0.62)
    e.line(0.57, 0.38, 0.43, 0.62)


def black_emperor(e: Engraving) -> None:
    e.polyline(
        [
            (0.30, 0.62),
            (0.30, 0.38),
            (0.40, 0.50),
            (C, 0.32),
            (0.60, 0.48),
            (0.71, 0.36),
            (0.70, 0.62),
        ],
        closed=True,
    )
    e.line(0.30, 0.68, 0.70, 0.68)
    e.disc(C, 0.42, 0.025)


def justiciar(e: Engraving) -> None:
    e.line(C, 0.24, C, 0.74)
    e.line(0.28, 0.34, 0.72, 0.34)
    for x in (0.28, 0.72):
        e.line(x, 0.34, x - 0.07, 0.54)
        e.line(x, 0.34, x + 0.07, 0.54)
        e.arc(x, 0.54, 0.08, 0.04, 0, math.pi)
    e.line(0.40, 0.74, 0.60, 0.74)


def eternal_aeon(e: Engraving) -> None:
    e.arc(C, C, 0.24, 0.24, 0.3, TAU - 0.3)
    e.arc(C, C, 0.16, 0.16, math.pi + 0.3, math.pi + TAU - 0.3)
    e.polyline([(C + 0.22, C - 0.12), (C + 0.24, C - 0.07), (C + 0.29, C - 0.09)])


def chaos_primogenitor(e: Engraving) -> None:
    e.arc(C, C, 0.2, 0.25)
    e.arc(0.47, 0.52, 0.08, 0.11, 0.5, 5.2)
    e.stipple(0.36, 0.34, 0.64, 0.70, every=6)


def patriarch(e: Engraving) -> None:
    e.line(C, 0.22, C, 0.58)
    for dx in (-0.16, -0.08, 0.08, 0.16):
        e.polyline([(C, 0.58), (C + dx, 0.70), (C + dx * 1.4, 0.80)])
    for dx in (-0.12, 0.12):
        e.polyline([(C, 0.40), (C + dx, 0.30)])


def chaos_mist(e: Engraving) -> None:
    e.polyline([(0.34, 0.30), (0.66, 0.30), (0.66, 0.70), (0.34, 0.70)], closed=True)
    for k in range(4):
        e.line(0.38, 0.38 + k * 0.08, 0.62, 0.38 + k * 0.08)
    for k in range(3):
        e.wave(0.20, 0.80, 0.46 + k * 0.08, 0.02, 3)


def condenser(e: Engraving) -> None:
    e.disc(C, C, 0.07)
    for r in (0.15, 0.24):
        e.circle(C, C, r)
    for i in range(8):
        a = TAU * i / 8
        e.line(
            C + 0.34 * math.cos(a),
            C + 0.34 * math.sin(a),
            C + 0.27 * math.cos(a),
            C + 0.27 * math.sin(a),
        )


def everlasting(e: Engraving) -> None:
    for k in range(3):
        r = 0.08 + k * 0.08
        e.arc(0.38, C, r, r, -0.8, 0.8)
        e.arc(0.62, C, r, r, math.pi - 0.8, math.pi + 0.8)
    e.disc(C, C, 0.03)


def second_law(e: Engraving) -> None:
    for k in range(7):
        x = 0.24 + k * 0.087
        e.line(x, 0.66, x, 0.66 - 0.32 * (1 - k / 7))
    e.line(0.20, 0.68, 0.80, 0.68)


def sublunary_eye(e: Engraving) -> None:
    for k in range(3):
        d = 0.1 + k * 0.08
        e.polyline(
            [(C - d, C - d), (C + d, C - d), (C + d, C + d), (C - d, C + d)],
            closed=True,
        )
    _eye(e, C, C, 0.07, 0.03, pupil=True)


def eternal_edict(e: Engraving) -> None:
    e.line(C, 0.24, C, 0.46)
    for dx in (-0.18, -0.06, 0.06, 0.18):
        e.polyline([(C, 0.46), (C + dx, 0.62), (C + dx, 0.76)])
    e.arc(C, 0.24, 0.04, 0.04)


def tail_devourer(e: Engraving) -> None:
    e.arc(C, C, 0.24, 0.24, 0.45, TAU - 0.15)
    e.arc(C, C, 0.18, 0.18, 0.55, TAU - 0.25)
    e.polyline([(C + 0.24, C - 0.04), (C + 0.29, C + 0.06), (C + 0.2, C + 0.08)])
    e.dot(C + 0.23, C + 0.02)


def talisman_haoli(e: Engraving) -> None:
    for k in range(4):
        e.wave(0.18, 0.82, 0.58 + k * 0.06, 0.02, 2)
    e.polyline([(0.36, 0.54), (0.36, 0.30), (0.64, 0.30), (0.64, 0.54)])
    e.line(0.32, 0.30, 0.68, 0.30)


def talisman_celestial_master(e: Engraving) -> None:
    e.polyline([(0.38, 0.22), (0.62, 0.22), (0.62, 0.78), (0.38, 0.78)], closed=True)
    e.polyline(
        [(C, 0.30), (0.44, 0.40), (0.56, 0.48), (0.44, 0.56), (0.56, 0.64), (C, 0.72)]
    )


def talisman_luo(e: Engraving) -> None:
    for k in range(3):
        e.arc(C, C, 0.08 + k * 0.08, 0.06 + k * 0.08)
    e.stipple(0.42, 0.44, 0.58, 0.56, every=3)


def talisman_buddhist(e: Engraving) -> None:
    e.circle(C, 0.40, 0.14)
    for i in range(12):
        a = TAU * i / 12
        e.line(
            C + 0.17 * math.cos(a),
            0.40 + 0.17 * math.sin(a),
            C + 0.22 * math.cos(a),
            0.40 + 0.22 * math.sin(a),
        )
    e.polyline([(C, 0.54), (C, 0.76)])
    e.polyline([(C, 0.68), (0.57, 0.68)])
    e.polyline([(C, 0.74), (0.55, 0.74)])


MOTIFS: dict[str, Motif] = {
    "fool": fool,
    "error": error,
    "door": door,
    "visionary": visionary,
    "sun": sun,
    "tyrant": tyrant,
    "white-tower": white_tower,
    "hanged-man": hanged_man,
    "darkness": darkness,
    "death": death,
    "twilight-giant": twilight_giant,
    "demoness": demoness,
    "red-priest": red_priest,
    "hermit": hermit,
    "paragon": paragon,
    "wheel-of-fortune": wheel_of_fortune,
    "mother": mother,
    "moon": moon,
    "abyss": abyss,
    "chained": chained,
    "black-emperor": black_emperor,
    "justiciar": justiciar,
    "eternal-aeon": eternal_aeon,
    "chaos-primogenitor": chaos_primogenitor,
    "patriarch": patriarch,
    "chaos-mist": chaos_mist,
    "condenser": condenser,
    "everlasting": everlasting,
    "second-law": second_law,
    "sublunary-eye": sublunary_eye,
    "eternal-edict": eternal_edict,
    "tail-devourer": tail_devourer,
    "talisman-haoli": talisman_haoli,
    "talisman-celestial-master": talisman_celestial_master,
    "talisman-luo": talisman_luo,
    "talisman-buddhist": talisman_buddhist,
}


def emblem(pathway: str, columns: int = 22, rows: int = 11) -> list[str]:
    """一枚徽记的盲文点阵行；没有专属意象的路线只画印章外环。"""
    canvas = Engraving(columns, rows)
    _seal(canvas)
    motif = MOTIFS.get(pathway)
    if motif is not None:
        motif(canvas)
    return canvas.rows_text()


def frontispiece(columns: int = 44, rows: int = 10) -> list[str]:
    """标题卷首：煤气灯时代的城市屋脊、教堂尖顶与一弯新月。"""
    e = Engraving(columns, rows)
    roof = [
        (0.0, 0.92),
        (0.04, 0.92),
        (0.04, 0.74),
        (0.08, 0.66),
        (0.12, 0.74),
        (0.12, 0.80),
        (0.18, 0.80),
        (0.18, 0.70),
        (0.22, 0.70),
        (0.22, 0.62),
        (0.24, 0.62),
        (0.24, 0.70),
        (0.30, 0.70),
        (0.30, 0.78),
        (0.36, 0.78),
        (0.36, 0.58),
        (0.40, 0.50),
        (0.44, 0.58),
        (0.44, 0.78),
        (0.47, 0.78),
        (0.47, 0.40),
        (0.49, 0.28),
        (0.50, 0.08),
        (0.51, 0.28),
        (0.53, 0.40),
        (0.53, 0.78),
        (0.58, 0.78),
        (0.58, 0.64),
        (0.64, 0.56),
        (0.70, 0.64),
        (0.70, 0.76),
        (0.74, 0.76),
        (0.74, 0.66),
        (0.76, 0.66),
        (0.76, 0.58),
        (0.78, 0.58),
        (0.78, 0.76),
        (0.84, 0.76),
        (0.84, 0.70),
        (0.90, 0.70),
        (0.90, 0.82),
        (0.96, 0.82),
        (0.96, 0.92),
        (1.0, 0.92),
    ]
    e.polyline(roof)
    e.line(0.47, 0.42, 0.53, 0.42)
    e.circle(0.50, 0.50, 0.012)
    for x in (0.20, 0.27, 0.39, 0.61, 0.67, 0.81, 0.87):
        e.dot(x, 0.86)
    e.arc(0.80, 0.24, 0.05, 0.16, math.pi * 0.42, math.pi * 1.58)
    e.arc(0.825, 0.24, 0.04, 0.14, math.pi * 0.47, math.pi * 1.53)
    for x, y in ((0.12, 0.18), (0.27, 0.10), (0.36, 0.30), (0.64, 0.14), (0.93, 0.36)):
        e.dot(x, y)
    for k in range(3):
        e.wave(0.0, 1.0, 0.96 + k * 0.0, 0.006, 9)
    return e.rows_text()
