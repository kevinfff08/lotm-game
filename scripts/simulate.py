"""批量模拟：python scripts/simulate.py --lives 100 [--pathway fool]"""

import argparse
import sys
from pathlib import Path

from engine.assembly import Engine
from foundation.typed_toml import TypedTomlReader
from schemas.config_simulation import SimulationConfig
from simulation.batch import BatchSimulator

SIMULATION_CONFIG = (
    Path(__file__).resolve().parent.parent / "configs" / "simulation.toml"
)


def main() -> None:
    """解析参数并输出各途径的模拟统计。"""
    parser = argparse.ArgumentParser(description="批量模拟自动人生")
    parser.add_argument("--lives", type=int, default=50)
    parser.add_argument("--pathway", action="append", default=[])
    parser.add_argument("--background", default="bg-clerk")
    parser.add_argument("--location", default="tingen")
    parser.add_argument("--persona", action="append", default=[])
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    engine = Engine.load()
    config = TypedTomlReader().load_file(SIMULATION_CONFIG, SimulationConfig)
    simulator = BatchSimulator(engine, config, args.background, args.location)
    for pathway in args.pathway or list(engine.content.pathways):
        for persona in args.persona or list(config.personas):
            stats = simulator.run(pathway, persona, args.lives)
            print(simulator.report(pathway, persona, stats), flush=True)


if __name__ == "__main__":
    main()
