"""徽记的测试：每条成长路线都有专属图样，输出尺寸稳定。"""

from engine.assembly import Engine
from ui.emblems import MOTIFS, emblem, frontispiece

COLUMNS = 22
ROWS = 11


def test_every_pathway_has_its_own_emblem() -> None:
    content = Engine.load().content
    assert set(content.pathways) <= set(MOTIFS)


def test_emblem_and_frontispiece_sizes_are_stable() -> None:
    rows = emblem("fool", COLUMNS, ROWS)
    assert len(rows) == ROWS
    assert all(len(row) == COLUMNS for row in rows)
    assert len(frontispiece()) > 0
