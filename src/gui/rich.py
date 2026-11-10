"""富文本：把正文、名称和条目引用转换为页面可以直接显示的数据。

页面上的一段文字是若干片段的列表；片段 {"t": 文字} 是普通文字，带 "r" 的片段是链接，
"r" 是条目引用 {"kind", "name", "seq"}，页面点击后原样交回 Python 打开该条目。
"""

import re

from content.catalog import Catalog
from schemas.library import EntryRef, Kind

PARAGRAPH = re.compile(r"\n\s*\n|\n")
DATE_PARTS = ("年", "月", "日")

type Json = dict[str, object]
type Segments = list[Json]


class RichText:
    """依赖条目目录完成名称解析的转换器。"""

    def __init__(self, catalog: Catalog) -> None:
        self._catalog = catalog

    def ref(self, ref: EntryRef) -> Json:
        """条目引用的页面形式。"""
        return {"kind": ref.kind.value, "name": ref.name, "seq": ref.sequence}

    def parse(self, raw: dict[str, object]) -> EntryRef:
        """页面交回的引用；不存在时抛出 ValueError。"""
        try:
            ref = EntryRef(
                Kind(str(raw["kind"])), str(raw["name"]), int(str(raw["seq"]))
            )
        except (KeyError, ValueError) as error:
            raise ValueError("无法识别的条目") from error
        if not self._catalog.has(ref):
            raise ValueError(f"没有这个条目：{ref.name}")
        return ref

    def segments(self, text: str) -> Segments:
        """一段正文。"""
        return [
            {"t": part.text}
            if part.target is None
            else {"t": part.text, "r": self.ref(part.target)}
            for part in self._catalog.segments(text)
        ]

    def paragraphs(self, text: str) -> list[Segments]:
        """多段正文，按换行分段。"""
        return [
            self.segments(part)
            for part in PARAGRAPH.split(text.strip())
            if part.strip()
        ]

    def link(self, ref: EntryRef, label: str = "") -> Segments:
        """指向条目的链接，默认显示条目名称。"""
        return [{"t": label or self.title(ref), "r": self.ref(ref)}]

    def name(self, name: str, kind: Kind) -> Segments:
        """结构化字段里的名称：能找到条目时是链接，否则是普通文字；没写名称时没有任何片段。"""
        if not name:
            return []
        ref = self._catalog.resolve_kind(name, kind)
        return self.link(ref, name) if ref is not None else [{"t": name}]

    def title(self, ref: EntryRef) -> str:
        """条目显示名；序列附带途径与序列号。"""
        entry = self._catalog.get(ref)
        if ref.kind is Kind.SEQUENCE:
            return f"{ref.name}·序列{ref.sequence} {entry.title}"
        return entry.title

    def when(self, date: str, when: str) -> str:
        """时间说明：优先用 when，否则把 date 写成中文；都没有时为“时间未知”。"""
        if when:
            return when
        if not date:
            return "时间未知"
        parts = date.split("-")
        return "".join(
            f"{int(value)}{unit}"
            for value, unit in zip(parts, DATE_PARTS, strict=False)
        )
