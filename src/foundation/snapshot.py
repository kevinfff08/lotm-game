"""快照编解码：把状态 dataclass 与 JSON 互转，读回时走严格类型校验。"""

import dataclasses
import enum
import json
import typing

from foundation.typed_toml import TypedTomlReader


class SnapshotCodec:
    """状态对象与 JSON 文本之间的双向转换。"""

    def __init__(self) -> None:
        self._reader = TypedTomlReader()

    def dumps(self, value: object) -> str:
        """把状态对象编码为 JSON 文本。"""
        return json.dumps(_plain(value), ensure_ascii=False, sort_keys=True)

    def loads[T](self, text: str, model: type[T], source: str) -> T:
        """把 JSON 文本严格解码为 model。"""
        return self._reader.convert(json.loads(text), model, source)


def _plain(value: object) -> object:
    if isinstance(value, enum.Enum):
        return value.value
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _plain(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if isinstance(value, dict):
        table = typing.cast(dict[object, object], value)
        return {str(_plain(key)): _plain(item) for key, item in table.items()}
    if isinstance(value, set | frozenset):
        members = typing.cast(set[object], value)
        return sorted((_plain(item) for item in members), key=str)
    if isinstance(value, list | tuple):
        sequence = typing.cast(list[object], value)
        return [_plain(item) for item in sequence]
    return value
