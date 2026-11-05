"""页面可调用的接口：转发给展示层，把错误包装为可显示的消息。"""

from collections.abc import Callable

from gui.presenter import Presenter


class Bridge:
    """暴露给窗口页面的方法；每个方法返回可序列化的字典。"""

    def __init__(self, presenter: Presenter) -> None:
        self._p = presenter

    def _safe(self, call: Callable[[], object]) -> object:
        try:
            return call()
        except ValueError as error:
            return {"error": str(error)}

    def home(self) -> object:
        """首页。"""
        return self._safe(self._p.home)

    def section(self, key: str) -> object:
        """入口页。"""
        return self._safe(lambda: self._p.section(str(key)))

    def entry(self, ref: dict[str, object]) -> object:
        """条目页。"""
        return self._safe(lambda: self._p.entry(ref))

    def search(self, query: str) -> object:
        """搜索。"""
        return self._safe(lambda: self._p.search(str(query)))
