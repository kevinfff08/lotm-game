"""市场与调配：黑市报价、买卖、世界储备扣减与魔药调配（设计第六篇）。"""

from dataclasses import dataclass

from content.library import ContentLibrary
from engine.effects import EffectApplier
from schemas.character_parts import FormulaStage, Potion
from schemas.config import GameConfig
from schemas.materials import ChannelKind, Material, MaterialRole
from schemas.stats import Stat
from schemas.world_state import RunState

USABLE_FORMULA = (FormulaStage.UNVERIFIED, FormulaStage.VERIFIED)
POLLUTION_STEP = 10


@dataclass(frozen=True, slots=True)
class Offer:
    """一条报价：物品或配方。"""

    target: str
    name: str
    price: int
    is_formula: bool


class Market:
    """当地黑市与调配台。"""

    def __init__(
        self, content: ContentLibrary, config: GameConfig, effects: EffectApplier
    ) -> None:
        self._content = content
        self._config = config
        self._effects = effects

    def reserve_key(self, pathway: str, sequence: int) -> str:
        """世界储备计数的键。"""
        return f"{pathway}:{sequence}"

    def offers(self, run: RunState) -> list[Offer]:
        """当前地点黑市可买的物品与配方。"""
        here = run.character.location
        result: list[Offer] = []
        for material in self._content.materials.values():
            if not any(
                c.kind is ChannelKind.BLACK_MARKET and c.target == here
                for c in material.channels
            ):
                continue
            if self._sold_out(run, material):
                continue
            result.append(
                Offer(material.id, material.name, self.price(material), False)
            )
        for formula in self._content.formulas.values():
            if any(
                c.kind is ChannelKind.BLACK_MARKET and c.target == here
                for c in formula.channels
            ):
                if run.character.formulas.get(formula.id) in USABLE_FORMULA:
                    continue
                name = self._content.sequence(formula.pathway, formula.sequence).name
                price = self.formula_price(formula.sequence)
                result.append(Offer(formula.id, f"{name}配方", price, True))
        return result

    def price(self, material: Material) -> int:
        """黑市成交价（便士）。"""
        eco = self._config.economy
        if material.role is MaterialRole.MAIN and material.sequence is not None:
            base = eco.main_price_by_sequence[material.sequence] * eco.pence_per_pound
        else:
            base = material.price_pence
        purity = max(
            1
            - eco.pollution_discount_per_ten
            * sum(material.pollution.values())
            / POLLUTION_STEP,
            eco.purity_floor,
        )
        return int(base * eco.black_market_factor * purity)

    def formula_price(self, sequence: int) -> int:
        """配方的黑市价（便士）。"""
        eco = self._config.economy
        base = (
            eco.main_price_by_sequence[sequence]
            * eco.pence_per_pound
            * eco.formula_ratio
        )
        return int(base * eco.black_market_factor)

    def appraisal_cost(self, formula_id: str) -> int:
        """配方鉴定费：参考价的配置比例（第六篇）。"""
        formula = self._content.formulas[formula_id]
        ratio = self._config.economy.appraisal_formula_ratio
        return int(self.formula_price(formula.sequence) * ratio)

    def buy(self, run: RunState, offer: Offer) -> list[str]:
        """购买一条报价；现金不足时不成交。"""
        character = run.character
        if character.cash < offer.price:
            return ["现金不足"]
        self._effects.change_stat(character, Stat.CASH, -offer.price)
        if offer.is_formula:
            character.formulas[offer.target] = FormulaStage.UNVERIFIED
            return [f"买到了{offer.name}（尚未鉴定）"]
        material = self._content.materials[offer.target]
        self.take_from_reserve(run, material)
        character.items[material.id] = character.items.get(material.id, 0) + 1
        character.item_days[material.id] = run.world.day
        return [f"买到了{material.name}"]

    def sell(self, run: RunState, material_id: str) -> list[str]:
        """按回购价卖出一件物品。"""
        character = run.character
        if character.items.get(material_id, 0) <= 0:
            return ["你没有这件东西"]
        material = self._content.materials[material_id]
        if not material.tradable:
            return [f"{material.name}无法在黑市出手"]
        price = int(self.price(material) * self._config.economy.buyback_ratio)
        character.items[material_id] -= 1
        if character.items[material_id] == 0:
            del character.items[material_id]
        self._effects.change_stat(character, Stat.CASH, price)
        return [f"卖出{material.name}，得到{price}便士"]

    def take_from_reserve(self, run: RunState, material: Material) -> None:
        """取得一份主材料时扣减世界储备。"""
        if (
            material.role is MaterialRole.MAIN
            and material.pathway
            and material.sequence is not None
        ):
            key = self.reserve_key(material.pathway, material.sequence)
            if key in run.world.reserves:
                run.world.reserves[key] = max(run.world.reserves[key] - 1, 0)

    def brew_blockers(self, run: RunState, formula_id: str) -> list[str]:
        """调配前的缺项；只缺辅材时仍可冒险调配。"""
        character = run.character
        if character.formulas.get(formula_id) not in USABLE_FORMULA:
            return ["没有完整的配方"]
        formula = self._content.formulas[formula_id]
        return [
            f"缺少主材料：{self._content.materials[item].name}"
            for item, count in formula.main.items()
            if character.items.get(item, 0) < count
        ]

    def missing_auxiliary(self, run: RunState, formula_id: str) -> int:
        """缺少的辅材种类数。"""
        formula = self._content.formulas[formula_id]
        return sum(
            1
            for item, count in formula.auxiliary.items()
            if run.character.items.get(item, 0) < count
        )

    def brew(self, run: RunState, formula_id: str) -> Potion:
        """调配一瓶魔药，消耗材料；调用前应确认没有阻碍。"""
        character = run.character
        formula = self._content.formulas[formula_id]
        missing = self.missing_auxiliary(run, formula_id)
        pollution: dict[str, int] = {}
        for item, count in (*formula.main.items(), *formula.auxiliary.items()):
            held = character.items.get(item, 0)
            used = min(held, count)
            if used:
                for source, value in self._content.materials[item].pollution.items():
                    pollution[source] = pollution.get(source, 0) + value
                character.items[item] = held - used
                if character.items[item] == 0:
                    del character.items[item]
        potion = Potion(
            formula=formula_id,
            pathway=formula.pathway,
            sequence=formula.sequence,
            brewed_day=run.world.day,
            missing_auxiliary=missing,
            pollution=pollution,
        )
        character.potions.append(potion)
        return potion

    def _sold_out(self, run: RunState, material: Material) -> bool:
        if material.role is not MaterialRole.MAIN or not material.pathway:
            return False
        if material.sequence is None:
            return False
        key = self.reserve_key(material.pathway, material.sequence)
        return run.world.reserves.get(key, 1) <= 0
