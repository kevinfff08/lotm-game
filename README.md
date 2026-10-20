# 诡秘之主小游戏

以《诡秘之主》《宿命之环》为背景、以途径晋升为核心的游戏。

```
诡秘之主小游戏/
  src/                    游戏源代码（子系统待设计确定后补入）
    schemas/              跨模块边界的数据类型定义
    foundation/           工程底座：带类型的 TOML 读取、可复现随机源
    content/              内容库与校验（加载并检查全部内容数据）
      data/               游戏内容数据（途径、事件、材料、势力等 TOML）
    engine/               规则引擎（纯逻辑组件：检定、扮演、失控、晋升、日结等）
    persistence/          运行数据：存档与跨局卷宗（位于 LOTM_GAME_HOME）
    ui/                   终端界面（Textual）
    simulation/           批量模拟与自动游玩（调平与验收）
  configs/                运行参数（经类型化配置加载，代码中无魔法数字）
  scripts/                薄入口脚本，只解析参数并调用包内代码
  tests/                  fast / slow 测试
    fixtures/             测试夹具源码
  design/                 游戏设计文档（唯一存放处，一份文档一个方面）
  .github/                CI 工作流与 PR 模板
```
