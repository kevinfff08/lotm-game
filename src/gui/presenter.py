"""展示层：首页、入口页、条目页与搜索。页面只负责显示，所有数据在这里整理好。"""

from pathlib import Path

from content.catalog import Catalog
from content.loader import ContentLoader
from content.relations import Relations
from content.search import SearchIndex
from gui.pages import PageBuilder
from gui.rich import Json, RichText
from gui.sections import SectionBuilder
from schemas.config import UiConfig

WEB_ROOT = Path(__file__).resolve().parent / "web"


class Presenter:
    """把内容库转成页面数据。"""

    def __init__(self, catalog: Catalog, config: UiConfig) -> None:
        self._catalog = catalog
        self._config = config
        relations = Relations(catalog)
        self._rich = RichText(catalog)
        self._pages = PageBuilder(catalog, relations, self._rich)
        self._sections = SectionBuilder(catalog, relations, self._rich)
        self._search = SearchIndex(catalog, config.search_excerpt)

    @classmethod
    def load(cls, config: UiConfig, loader: ContentLoader | None = None) -> Presenter:
        """读取全部内容并装配展示层。"""
        return cls(Catalog((loader or ContentLoader()).load()), config)

    def home(self) -> Json:
        """首页：标题、入口与配色。"""
        config = self._config
        return {
            "title": config.title,
            "subtitle": config.subtitle,
            "disclaimer": config.disclaimer,
            "palette": dict(config.palette),
            "emblems": [pathway.emblem for pathway in self._catalog.library.pathways],
            "entrances": [
                {
                    "key": item.key,
                    "title": item.title,
                    "summary": item.summary,
                    "minor": item.minor,
                    "count": self._sections.count(item.key),
                }
                for item in config.entrances
            ],
        }

    def section(self, key: str) -> Json:
        """入口页。"""
        titles = {item.key: item.title for item in self._config.entrances}
        if key not in titles:
            raise ValueError(f"没有这个入口：{key}")
        return {"key": key, "title": titles[key], **self._sections.build(key)}

    def entry(self, raw: dict[str, object]) -> Json:
        """条目页；raw 是页面交回的条目引用。"""
        return self._pages.build(self._rich.parse(raw))

    def search(self, query: str) -> Json:
        """搜索结果：total 是命中的总数，items 最多列出 search_limit 条。"""
        hits = self._search.find(query)
        return {
            "query": query,
            "total": len(hits),
            "items": [
                {
                    "ref": self._rich.ref(hit.ref),
                    "title": self._rich.title(hit.ref),
                    "kind": hit.ref.kind.value,
                    "summary": self._rich.segments(self._catalog.get(hit.ref).summary),
                    "excerpt": hit.excerpt,
                }
                for hit in hits[: self._config.search_limit]
            ],
        }
