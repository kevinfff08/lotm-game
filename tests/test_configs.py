"""配置文件的基本校验：配置损坏会让参数被静默读错。"""

import tomllib
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent.parent / "configs"


def test_all_configs_are_valid_toml() -> None:
    for path in CONFIG_DIR.glob("*.toml"):
        with path.open("rb") as handle:
            tomllib.load(handle)
