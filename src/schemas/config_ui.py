"""界面配置：配色、动效与失控异化参数（设计第十二篇）。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PaletteConfig:
    """基础配色（真彩色十六进制）。"""

    background: str
    panel: str
    text: str
    muted: str
    border: str
    focus: str
    safe: str
    warn: str
    danger: str
    unknown: str
    disabled: str


@dataclass(frozen=True, slots=True)
class MotionConfig:
    """文字动效参数（毫秒）。"""

    typewriter_char_ms: int
    typewriter_max_ms: int
    highlight_ms: int


@dataclass(frozen=True, slots=True)
class DistortionConfig:
    """失控时叙述层异化的参数。"""

    erosion_percent: int
    hallucinations: tuple[str, ...]
    glitch_marks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GuideSection:
    """说明的一节。"""

    title: str
    body: str


@dataclass(frozen=True, slots=True)
class GuideConfig:
    """新手说明：开篇、凡人提示与分节帮助。"""

    intro: str
    mortal_hint: str
    sections: tuple[GuideSection, ...]


@dataclass(frozen=True, slots=True)
class UiConfig:
    """全部界面配置。"""

    palette: PaletteConfig
    motion: MotionConfig
    distortion: DistortionConfig
    guide: GuideConfig
    title: str
    subtitle: str
    tagline: str
    disclaimer: str
    log_lines: int
