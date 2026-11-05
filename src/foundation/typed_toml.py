"""带类型的 TOML 读取器：把 TOML 文本严格转换为冻结的 dataclass 模型。

配置与内容数据都经由这里进入程序。任何字段缺失、多余或类型不符都会立刻报错，
绝不静默补默认值以外的数据，避免错误数据流入百科。
"""

import dataclasses
import enum
import tomllib
import types
import typing
from pathlib import Path


class TypedTomlError(ValueError):
    """TOML 数据与目标模型不符时抛出，消息中带有出错位置。"""


class TypedTomlReader:
    """把 TOML 数据转换为指定 dataclass 模型的读取器。"""

    def load_file[T](self, path: Path, model: type[T]) -> T:
        """读取一个 TOML 文件并转换为 model。"""
        with path.open("rb") as handle:
            try:
                raw = tomllib.load(handle)
            except tomllib.TOMLDecodeError as error:
                raise TypedTomlError(f"{path}: TOML 语法错误：{error}") from error
        return self.convert(raw, model, str(path))

    def load_text[T](self, text: str, model: type[T], source: str) -> T:
        """解析 TOML 文本并转换为 model，source 用于报错定位。"""
        try:
            raw = tomllib.loads(text)
        except tomllib.TOMLDecodeError as error:
            raise TypedTomlError(f"{source}: TOML 语法错误：{error}") from error
        return self.convert(raw, model, source)

    def convert[T](self, raw: object, model: type[T], where: str) -> T:
        """把已解析的原始数据转换为 model，where 是出错时报告的位置。"""
        return typing.cast(T, _convert(raw, model, where))


def _convert(raw: object, annotation: object, where: str) -> object:
    if isinstance(annotation, typing.TypeAliasType):
        return _convert(raw, annotation.__value__, where)
    origin = typing.get_origin(annotation)
    if annotation is typing.Any:
        return raw
    if origin is typing.Literal:
        allowed = typing.get_args(annotation)
        if raw not in allowed:
            raise TypedTomlError(f"{where}: 取值 {raw!r} 不在允许范围 {allowed}")
        return raw
    if origin is typing.Union or origin is types.UnionType:
        return _convert_union(raw, annotation, where)
    if origin is tuple:
        return _convert_tuple(raw, annotation, where)
    if origin is list or origin is set:
        return _convert_collection(raw, annotation, origin, where)
    if origin is dict:
        return _convert_dict(raw, annotation, where)
    if isinstance(annotation, type):
        return _convert_class(raw, annotation, where)
    raise TypedTomlError(f"{where}: 不支持的模型类型 {annotation!r}")


def _convert_union(raw: object, annotation: object, where: str) -> object:
    options = typing.get_args(annotation)
    if raw is None and type(None) in options:
        return None
    errors: list[str] = []
    for option in options:
        if option is type(None):
            continue
        try:
            return _convert(raw, option, where)
        except TypedTomlError as error:
            errors.append(str(error))
    raise TypedTomlError(
        f"{where}: 取值 {raw!r} 不符合任何可选类型：{'；'.join(errors)}"
    )


def _convert_tuple(raw: object, annotation: object, where: str) -> tuple[object, ...]:
    if not isinstance(raw, list):
        raise TypedTomlError(f"{where}: 需要数组，实际是 {type(raw).__name__}")
    items = typing.cast(list[object], raw)
    args = typing.get_args(annotation)
    if len(args) == 2 and args[1] is Ellipsis:
        return tuple(
            _convert(item, args[0], f"{where}[{i}]") for i, item in enumerate(items)
        )
    if len(items) != len(args):
        raise TypedTomlError(f"{where}: 需要 {len(args)} 个元素，实际 {len(items)} 个")
    return tuple(
        _convert(item, arg, f"{where}[{i}]")
        for i, (item, arg) in enumerate(zip(items, args, strict=True))
    )


def _convert_collection(
    raw: object, annotation: object, origin: object, where: str
) -> object:
    if not isinstance(raw, list):
        raise TypedTomlError(f"{where}: 需要数组，实际是 {type(raw).__name__}")
    items = typing.cast(list[object], raw)
    (item_type,) = typing.get_args(annotation)
    converted = [
        _convert(item, item_type, f"{where}[{i}]") for i, item in enumerate(items)
    ]
    return set(converted) if origin is set else converted


def _convert_dict(raw: object, annotation: object, where: str) -> dict[object, object]:
    if not isinstance(raw, dict):
        raise TypedTomlError(f"{where}: 需要表，实际是 {type(raw).__name__}")
    table = typing.cast(dict[str, object], raw)
    key_type, value_type = typing.get_args(annotation)
    return {
        _convert(key, key_type, f"{where}.<键>"): _convert(
            value, value_type, f"{where}.{key}"
        )
        for key, value in table.items()
    }


def _convert_class(raw: object, cls: type, where: str) -> object:
    if dataclasses.is_dataclass(cls):
        return _convert_dataclass(raw, cls, where)
    if issubclass(cls, enum.Enum):
        try:
            return cls(raw)
        except ValueError as error:
            allowed = [member.value for member in cls]
            raise TypedTomlError(
                f"{where}: 取值 {raw!r} 不是 {cls.__name__} 的成员 {allowed}"
            ) from error
    if cls is bool:
        if not isinstance(raw, bool):
            raise TypedTomlError(f"{where}: 需要布尔值，实际是 {raw!r}")
        return raw
    if cls is int:
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise TypedTomlError(f"{where}: 需要整数，实际是 {raw!r}")
        return raw
    if cls is float:
        if isinstance(raw, bool) or not isinstance(raw, int | float):
            raise TypedTomlError(f"{where}: 需要数值，实际是 {raw!r}")
        return float(raw)
    if cls is str:
        if not isinstance(raw, str):
            raise TypedTomlError(f"{where}: 需要字符串，实际是 {raw!r}")
        return raw
    raise TypedTomlError(f"{where}: 不支持的模型类型 {cls.__name__}")


def _convert_dataclass(raw: object, cls: type, where: str) -> object:
    if not isinstance(raw, dict):
        raise TypedTomlError(f"{where}: 需要表，实际是 {type(raw).__name__}")
    table = typing.cast(dict[str, object], raw)
    hints = typing.get_type_hints(cls)
    fields = {field.name: field for field in dataclasses.fields(cls) if field.init}
    unknown = sorted(set(table) - set(fields))
    if unknown:
        raise TypedTomlError(f"{where}: 未知字段 {unknown}")
    values: dict[str, object] = {}
    for name, field in fields.items():
        if name in table:
            values[name] = _convert(table[name], hints[name], f"{where}.{name}")
        elif (
            field.default is dataclasses.MISSING
            and field.default_factory is dataclasses.MISSING
        ):
            raise TypedTomlError(f"{where}: 缺少字段 {name}")
    return cls(**values)
