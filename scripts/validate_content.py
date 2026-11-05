"""校验百科内容：python scripts/validate_content.py"""

import sys

from content.catalog import Catalog
from content.loader import ContentLoader
from content.validation import ContentChecker
from gui.presenter import WEB_ROOT


def main() -> None:
    """输出全部问题；有问题时返回非零退出码。"""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    checker = ContentChecker(Catalog(ContentLoader().load()), WEB_ROOT)
    problems = checker.problems()
    for problem in problems:
        print(f"- {problem}")
    if problems:
        print(f"共 {len(problems)} 个问题")
        raise SystemExit(1)
    print("内容校验通过：" + checker.summary())


if __name__ == "__main__":
    main()
