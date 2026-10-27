"""页面可调用的接口：转发给展示层，把规则错误包装为可显示的消息。"""

from collections.abc import Callable

from gui.presenter import Presenter


class Bridge:
    """暴露给窗口页面的方法；每个方法返回可序列化的字典或列表。"""

    def __init__(self, presenter: Presenter) -> None:
        self._p = presenter

    def _safe(self, call: Callable[[], object]) -> object:
        try:
            return call()
        except ValueError as error:
            return {"error": str(error)}

    def title(self) -> object:
        """标题页。"""
        return self._safe(self._p.title)

    def new_life_form(self) -> object:
        """开局设定。"""
        return self._safe(self._p.new_life_form)

    def pathway_card(self, pathway_id: str) -> object:
        """途径卡片。"""
        return self._safe(lambda: self._p.pathway_card(pathway_id))

    def start_life(self, form: dict[str, object]) -> object:
        """开始新人生。"""
        return self._safe(lambda: self._p.start_life(form))

    def continue_life(self) -> object:
        """继续存档。"""
        return self._safe(self._p.continue_life)

    def save_and_quit(self) -> object:
        """保存并返回标题。"""
        return self._safe(self._p.save_and_quit)

    def state(self) -> object:
        """主界面数据。"""
        return self._safe(self._p.state)

    def select_entry(self, entry: str) -> object:
        """切换入口。"""
        return self._safe(lambda: self._p.select_entry(entry))

    def toggle_stable(self) -> object:
        """切换稳定文本。"""
        return self._safe(self._p.toggle_stable)

    def act(self, index: int, days: int) -> object:
        """执行行动。"""
        return self._safe(lambda: self._p.act(int(index), int(days)))

    def confirm_drink(self, index: int) -> object:
        """确认服药。"""
        return self._safe(lambda: self._p.confirm_drink(int(index)))

    def choose(self, index: int) -> object:
        """事件选择。"""
        return self._safe(lambda: self._p.choose(int(index)))

    def review_explanations(self, rule_id: str) -> object:
        """守则的候选解释。"""
        return self._safe(lambda: self._p.review_explanations(rule_id))

    def review(self, rule_id: str, guess: str) -> object:
        """复盘。"""
        return self._safe(lambda: self._p.review(rule_id, guess))

    def market(self) -> object:
        """黑市。"""
        return self._safe(self._p.market)

    def buy(self, index: int) -> object:
        """购买。"""
        return self._safe(lambda: self._p.buy(int(index)))

    def sell(self, material_id: str) -> object:
        """出售。"""
        return self._safe(lambda: self._p.sell(material_id))

    def finish_market(self) -> object:
        """结束交易。"""
        return self._safe(self._p.finish_market)

    def page(self, name: str) -> object:
        """查阅页。"""
        return self._safe(lambda: self._p.page(name))

    def archive(self) -> object:
        """卷宗馆（标题页可进入）。"""
        return self._safe(
            lambda: {"title": "卷宗馆", "blocks": self._p.archive_blocks()}
        )

    def guide(self) -> object:
        """说明（任何时候可进入）。"""
        return self._safe(lambda: {"title": "说明", "blocks": self._p.guide_blocks()})
