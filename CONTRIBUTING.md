# 贡献规范

以下规范适用于所有贡献者，无论是人还是 AI。

## Git 流程

`main` 受保护，禁止直接推送，一切改动走 PR。一个功能改动 = 一个分支 = 一个 PR；分支名 `type/short-description`，type 只有 `feat | fix | refactor | test | docs | chore`。PR 小：1 到 3 个原子 commit，一个 commit 只做一件事。commit 信息遵循 Conventional Commits：`type(scope): summary`。只用 squash merge，合并即删分支。CI 全绿才许合并，合并前必须读到 CI 的通过结论，不以等待循环退出代替。修复分支一律从最新的 `origin/main` 新建，不在旧分支上续做。PR 描述四栏：做了什么、为什么、怎么验证、检查清单。

- 本仓库的 GitHub 分支保护不可用：`main` 禁止直接推送靠纪律执行，没有例外。
- commit 信息的 `type(scope):` 后面，摘要用中文。
- CI 四闸（只在 PR 时触发）：`ruff format --check .`、`ruff check .`、`mypy --strict src`、`pytest -m "not slow"`。

## 代码规矩

组件优先：每个有状态的子系统是一个 class，配置构造注入，公有接口窄；纯辅助函数只能是组件所在模块的私有成员；公有裸函数只允许出现在契约模块（schemas、与非本语言代码配对的协议模块）。禁止裸字典跨模块边界：跨边界的数据形状一律是 schemas 包里的类型定义，一个方面一个模块，schema 模块只放类型与小派生视图，接近 150 行即拆。模块固定版式：docstring、imports、常量、类型与组件、私有辅助，不交错；一个模块只承载一个方面。零魔法数字：可调参数全部进 configs，经 typed config 加载。类型检查 strict 全覆盖，全签名标注。脚本薄：scripts 只解析参数并调用包内代码。

- 语言：标识符用英文；注释和 docstring 用中文。
- 布局：`src/` 下的每个目录直接作为顶层包，不设 `lotm_game` 中间层。
- 配置：`configs/` 下的 TOML 文件，用标准库 `tomllib` 读取，并加载为带类型的配置对象。
- 环境：conda 环境 `lotm_game`（Python 3.14）；依赖统一在 `pyproject.toml` 中声明，不锁版本；没有外部运行时。

## 测试

不追覆盖率；强制测试任何"静默出错会制造假数据"的面。测试分 fast（无外部运行时依赖，进 CI）与 slow（需外部运行时，本地跑）。夹具的事实由构造已知，夹具源码入库，夹具构建产物不入库。

- slow 测试用 `@pytest.mark.slow` 标记，在本地用 `pytest -m slow` 运行。

## 设计文档

- 游戏设计文档统一放在 `design/`，其他地方不记录设计。
- 每份文档只承载一个方面，边界清晰，内容自成完整；不允许把同一方面拆散在多处，也不允许零散的随手记录。
- 所有文档都用中文。
