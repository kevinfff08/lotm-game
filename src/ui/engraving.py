"""铜版画式点阵绘图：在点阵画布上画细线、圆弧与排线，输出为盲文点阵字符。

终端字符约为一比二的宽高，盲文字符每格含二乘四个点，因此点阵坐标近似正方。
图样一律以零到一的归一化坐标描述，与画布尺寸无关。
"""

import itertools
import math

BRAILLE_BASE = 0x2800
# 盲文字符中各点的位：(列, 行) -> 位值
DOT_BITS = {
    (0, 0): 0x01,
    (0, 1): 0x02,
    (0, 2): 0x04,
    (1, 0): 0x08,
    (1, 1): 0x10,
    (1, 2): 0x20,
    (0, 3): 0x40,
    (1, 3): 0x80,
}
CELL_WIDTH = 2
CELL_HEIGHT = 4
FULL_TURN = 2 * math.pi


class Engraving:
    """一块点阵画布；坐标为零到一的归一化值，原点在左上。"""

    def __init__(self, columns: int, rows: int) -> None:
        self.columns = columns
        self.rows = rows
        self.width = columns * CELL_WIDTH
        self.height = rows * CELL_HEIGHT
        self._dots: set[tuple[int, int]] = set()

    def dot(self, x: float, y: float) -> None:
        """点亮一个归一化坐标处的点。"""
        px = round(x * (self.width - 1))
        py = round(y * (self.height - 1))
        if 0 <= px < self.width and 0 <= py < self.height:
            self._dots.add((px, py))

    def line(self, x0: float, y0: float, x1: float, y1: float) -> None:
        """细线：按点距取样。"""
        steps = max(
            2, int(max(abs(x1 - x0) * self.width, abs(y1 - y0) * self.height) * 2)
        )
        for i in range(steps + 1):
            t = i / steps
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)

    def polyline(self, points: list[tuple[float, float]], closed: bool = False) -> None:
        """折线；closed 为真时首尾相连。"""
        pairs = list(itertools.pairwise(points))
        if closed and len(points) > 2:
            pairs.append((points[-1], points[0]))
        for (x0, y0), (x1, y1) in pairs:
            self.line(x0, y0, x1, y1)

    def arc(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float | None = None,
        start: float = 0.0,
        end: float = FULL_TURN,
    ) -> None:
        """椭圆弧；角度以弧度计，零指向右侧，顺时针为正（屏幕坐标）。"""
        ry = rx if ry is None else ry
        steps = max(12, int((end - start) * max(rx * self.width, ry * self.height)))
        for i in range(steps + 1):
            angle = start + (end - start) * i / steps
            self.dot(cx + rx * math.cos(angle), cy + ry * math.sin(angle))

    def circle(self, cx: float, cy: float, r: float) -> None:
        """整圆。"""
        self.arc(cx, cy, r)

    def disc(self, cx: float, cy: float, r: float) -> None:
        """实心圆。"""
        span = int(r * self.width) + 1
        for ix in range(-span, span + 1):
            for iy in range(-span, span + 1):
                x = ix / (self.width - 1)
                y = iy / (self.height - 1)
                if x * x + y * y <= r * r:
                    self.dot(cx + x, cy + y)

    def hatch(
        self,
        cx: float,
        cy: float,
        r: float,
        spacing: float = 0.06,
        slant: float = 1.0,
    ) -> None:
        """圆内的斜向排线，模仿铜版画的阴影。"""
        offset = -2 * r
        while offset <= 2 * r:
            for i in range(int(4 * r * self.width) + 1):
                t = -2 * r + i / (self.width - 1)
                x = t
                y = slant * t + offset
                if x * x + y * y <= r * r:
                    self.dot(cx + x, cy + y)
            offset += spacing

    def stipple(
        self, x0: float, y0: float, x1: float, y1: float, every: int = 3
    ) -> None:
        """矩形区域内的点刻阴影。"""
        for px in range(round(x0 * (self.width - 1)), round(x1 * (self.width - 1))):
            for py in range(
                round(y0 * (self.height - 1)), round(y1 * (self.height - 1))
            ):
                if (px + 2 * py) % every == 0:
                    self._dots.add((px, py))

    def wave(
        self, x0: float, x1: float, y: float, amplitude: float, periods: float
    ) -> None:
        """一条水平波线（雾、水、声波）。"""
        steps = int((x1 - x0) * self.width * 2) + 2
        for i in range(steps + 1):
            t = i / steps
            x = x0 + (x1 - x0) * t
            self.dot(x, y + amplitude * math.sin(t * periods * FULL_TURN))

    def rows_text(self) -> list[str]:
        """按行输出盲文字符。"""
        lines = []
        for row in range(self.rows):
            chars = []
            for column in range(self.columns):
                bits = 0
                for (dx, dy), bit in DOT_BITS.items():
                    if (column * CELL_WIDTH + dx, row * CELL_HEIGHT + dy) in self._dots:
                        bits |= bit
                chars.append(chr(BRAILLE_BASE + bits))
            lines.append("".join(chars))
        return lines
