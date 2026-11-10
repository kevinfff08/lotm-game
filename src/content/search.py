"""搜索：按名称、别名、身份与化名、简介、正文查找条目。

命中的位置决定先后：名称或别名完全相同的排最前，其次是名称以搜索词开头、名称里含有、
别名或化名里含有、简介里含有，只在正文里提到的排最后。同一档内按数据文件中的顺序。
"""

from content.catalog import Catalog
from schemas.library import Entry, SearchHit
from schemas.people import Person

EXACT, PREFIX, IN_TITLE, IN_ALIAS, IN_SUMMARY, IN_BODY = range(6)
ELLIPSIS = "……"


class SearchIndex:
    """把每个条目的名称与文字预先整理成纯文字，供反复搜索；构造后只读。"""

    def __init__(self, catalog: Catalog, excerpt_radius: int) -> None:
        self._radius = excerpt_radius
        self._rows = [
            (
                entry,
                _aliases(entry),
                _plain(catalog, entry.summary),
                tuple(_plain(catalog, text) for text in catalog.prose(entry.ref)),
            )
            for entry in catalog.entries()
        ]

    def find(self, words: str) -> tuple[SearchHit, ...]:
        """全部命中的条目，按命中位置排序；空白的搜索词没有结果。"""
        words = words.strip()
        if not words:
            return ()
        ranked: list[tuple[int, int, SearchHit]] = []
        for index, (entry, aliases, summary, body) in enumerate(self._rows):
            rank = _rank(entry.title, aliases, summary, words)
            if rank is not None:
                ranked.append((rank, index, SearchHit(entry.ref)))
                continue
            found = next((text for text in body if words in text), None)
            if found is not None:
                hit = SearchHit(entry.ref, self._excerpt(found, words))
                ranked.append((IN_BODY, index, hit))
        ranked.sort(key=lambda item: item[:2])
        return tuple(hit for _rank_value, _index, hit in ranked)

    def _excerpt(self, text: str, words: str) -> str:
        at = text.index(words)
        start = max(0, at - self._radius)
        end = min(len(text), at + len(words) + self._radius)
        piece = " ".join(text[start:end].split())
        return (
            f"{ELLIPSIS if start else ''}{piece}{ELLIPSIS if end < len(text) else ''}"
        )


def _aliases(entry: Entry) -> tuple[str, ...]:
    if isinstance(entry.payload, Person):
        return (*entry.other_names, *(item.name for item in entry.payload.identities))
    return entry.other_names


def _plain(catalog: Catalog, text: str) -> str:
    return "".join(segment.text for segment in catalog.segments(text))


def _rank(title: str, aliases: tuple[str, ...], summary: str, words: str) -> int | None:
    if title == words or words in aliases:
        return EXACT
    if title.startswith(words):
        return PREFIX
    if words in title:
        return IN_TITLE
    if any(words in name for name in aliases):
        return IN_ALIAS
    if words in summary:
        return IN_SUMMARY
    return None
