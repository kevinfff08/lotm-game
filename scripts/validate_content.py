"""校验游戏内容：python scripts/validate_content.py [--strict]"""

import argparse
import sys

from content.checker import ContentChecker


def main() -> None:
    """解析参数并输出校验结果；有问题时返回非零退出码。"""
    parser = argparse.ArgumentParser(description="校验 src/content/data 下的全部内容")
    parser.add_argument("--strict", action="store_true", help="按成品规模检查")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    checker = ContentChecker(strict=args.strict)
    problems = checker.problems()
    for problem in problems:
        print(f"- {problem}")
    if problems:
        print(f"共 {len(problems)} 个问题")
        raise SystemExit(1)
    print("内容校验通过：" + checker.summary())


if __name__ == "__main__":
    main()
