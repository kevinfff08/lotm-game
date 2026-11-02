# 它是怎么做出来的

这篇写给想知道《诡秘人生》怎样运作的人：代码怎么分层、点一下按钮之后发生了什么、内容是怎样写成的，以及想了解某个系统时该去哪里找。它只讲“在哪里、为什么这样”，具体规则以 [`design/`](../design) 下的设计文档为准。

## 一句话

**内容是数据，规则是代码，界面只是一层皮。**

- 途径、能力、扮演守则、事件、案件、配方、地点、势力、结局……全部写在 [`src/content/data/`](../src/content/data) 下的 TOML 文件里，代码里没有一句剧情。
- 规则引擎 [`src/engine/`](../src/engine) 是纯 Python，不知道窗口的存在，可以被测试、被自动玩家直接驱动。
- 窗口 [`src/gui/`](../src/gui) 用系统自带的网页引擎显示一个本地页面；页面只负责画出数据、转发点击，所有判断都在 Python 一侧。
- 所有数值参数在 [`configs/default.toml`](../configs/default.toml)，代码里没有写死的数字。

## 目录一览

| 目录 | 内容 |
| :-- | :-- |
| `src/content/data/` | 全部游戏内容（TOML），按途径、恩赐、案件、事件、世界、界域分文件夹 |
| `src/content/` | 读取内容的内容库，以及检查全部交叉引用的校验器 |
| `src/schemas/` | 所有数据的类型定义：内容、角色状态、世界状态、配置 |
| `src/engine/` | 规则引擎：检定、扮演、失控、晋升、案件、事件、日结、结局 |
| `src/gui/` | 桌面窗口：接口层、展示层，以及 `web/` 下的页面、样式与途径徽记 |
| `src/persistence/` | 存档与跨局卷宗 |
| `src/foundation/` | 底座：带类型的 TOML 读取、可复现的随机源、存档编码 |
| `src/simulation/` | 自动玩家，用来检查程序能否把一局人生走完 |
| `configs/` | 运行参数、界面文字与配色、模拟参数 |
| `design/` | 十九篇设计文档 |
| `scripts/` | `validate_content.py` 内容校验、`simulate.py` 批量自动游玩 |
| `tests/` | 测试 |

## 跟着一次点击走一遍

假设你在“线索与案件”下点了 **追查异象**。

1. **页面** [`web/app.js`](../src/gui/web/app.js) 只知道你点了第几个行动，把编号交给窗口接口：`api.act(index)`。
2. **接口层** [`bridge.py`](../src/gui/bridge.py) 把调用转给展示层；规则上不允许的操作会变成一条提示消息，而不是让窗口崩掉。
3. **展示层** [`presenter.py`](../src/gui/presenter.py) 从行动目录里取出这一项。服药、复盘这类需要先确认的行动在这里拦下，弹出对话框；其余的交给会话：`session.start(option)`。
4. **行动目录** [`catalog.py`](../src/engine/catalog.py) 事先列出了每个入口下有哪些行动、各要几天、为什么暂时做不了（缺材料、不在这座城市、进入条件未满足……）。
5. **会话** [`session.py`](../src/engine/session.py) 是界面唯一的入口，一个小小的状态机：*选行动 → 按耗时逐日推进 → 遇到事件停下等你选择 → 日结*。追查异象这一天，它请**事件导演** [`events.py`](../src/engine/events.py) 按地点、途径、序列、日期、冷却与权重抽一个“追查异象”事件；若抽到，有一定几率把一个**扮演情境**接在后面；没抽到时，可能遇上一件环境事件。
6. **你做出选择**，**选项结算** [`resolution.py`](../src/engine/resolution.py) 依次处理：能否选（能力、物品、凭据）→ 付出代价 → **检定** [`checks.py`](../src/engine/checks.py) → 应用**效果** [`effects.py`](../src/engine/effects.py)（线索、伤势、污染、贡献、解锁案件……）→ 把这次行为的标签交给**扮演** [`acting.py`](../src/engine/acting.py)，判断它符合还是违背你当前序列的守则。
7. **日结** [`daycycle.py`](../src/engine/daycycle.py) 结算这一天：恢复、魔药消化、失控压力、期限与周期事件，然后日期向前一天。生命骤降、失控负荷升高这类情况会让多日计划自动暂停，把决定交还给你。
8. **回到展示层**：它检查这一生是否结束（结束就交给 [`endings.py`](../src/engine/endings.py) 裁决结局），自动存档，再把整个画面需要的数据整理成一个字典还给页面。页面据此重画。

整个过程中，随机数都来自 [`dice.py`](../src/engine/dice.py) 与 [`random_source.py`](../src/foundation/random_source.py)：一局人生有自己的种子，读档之后结果不会因为重新加载而改变。

## 内容是怎样写成的

以贝克兰德的案件“雾中的停尸间”为例（[`cases/backlund.toml`](../src/content/data/cases/backlund.toml)）。一桩案件由三类东西组成：

**一个线索事件**，挂在“追查异象”上，只在贝克兰德出现，只出现一次。选项写明代价与检定，成功或失败都会解锁这桩案件：

```toml
[[events]]
id = "evt-case-backlund-morgue-lead"
title = "太轻的遗体"
action = "追查异象"
locations = ["backlund"]
weight = 30
max_times = 1

[[events.choices]]
text = "请他喝到天亮，套出更多细节"
cost = { "cash" = 12 }
check = { "main" = "交涉", "sub" = "察觉", "difficulty" = 30 }
facts = [{ "tags" = ["调查", "说服"], "cluster" = "雾中的停尸间", "position" = "主导" }]
success = { "text" = "……", "effects" = [{ "clues" = ["……"], "unlock_projects" = ["case-backlund-morgue"] }] }
```

**一个案件**，分三个阶段，每个阶段写明耗时、开始条件和到期时触发的事件：

```toml
[[projects]]
id = "case-backlund-morgue"
name = "雾中的停尸间"
category = "事件链"

[[projects.stages]]
name = "雾夜的门"
days = 1
event = "evt-case-backlund-morgue-1"
```

**每个阶段的抉择事件**。有的选项要求特定能力才能选，例如“看清玻璃瓶里装的是什么”需要灵视、暗夜感知之类的感知能力。能力是怎样开放选项的，写在途径文件里：黑暗途径的“暗夜感知”带有 `permissions = ["暗夜感知"]`，于是所有要求这项许可的选项都对不眠者敞开。

**扮演**也是这样接上的：选项上的 `facts` 标出这次行为的性质（调查、观察、守护、欺骗……），途径文件里每条守则用同样的标签声明什么算实践、什么算背离。比如不眠者的第二条守则把“观察、守护、救援”算作实践。引擎只做匹配，不写任何途径专属的判断。

写完内容后运行校验，它会一次列出全部问题，比如指向不存在内容的引用、没有任何能力提供的能力许可：

```bash
python scripts/validate_content.py --strict
```

## 各个系统去哪里找

| 系统 | 代码 | 设计文档 |
| :-- | :-- | :-- |
| 角色状态与派生数值 | `schemas/character.py`、`engine/derived.py` | [02 角色状态](../design/02-character-state.md) |
| 途径、序列与能力 | `content/data/pathways/`、`engine/abilities.py` | [03 途径与序列](../design/03-pathways-and-sequences.md) |
| 扮演与消化 | `engine/acting.py` | [04 扮演与消化](../design/04-acting-and-digestion.md)、[13 行为与实践](../design/13-behavior-and-practice.md) |
| 失控 | `engine/control.py`、`gui/distortion.py` | [05 失控](../design/05-loss-of-control.md) |
| 魔药、配方、材料与黑市 | `engine/market.py` | [06 魔药与材料](../design/06-potions-and-ingredients.md) |
| 晋升 | `engine/advancement.py`、`engine/anchors.py` | [07 晋升](../design/07-advancement.md) |
| 事件、检定与时间 | `engine/events.py`、`engine/resolution.py`、`engine/checks.py`、`engine/daycycle.py` | [08 事件与时间](../design/08-events-and-time.md) |
| 势力与关系 | `engine/factions.py`、`engine/people.py` | [09 势力与关系](../design/09-factions-and-relations.md) |
| 结局、图鉴与传承 | `engine/endings.py`、`engine/codex.py` | [10 结局、图鉴与传承](../design/10-endings-codex-legacy.md) |
| 世界、时间线与旅行 | `content/data/world/`、`engine/travel.py`、`engine/genesis.py` | [11 世界与背景](../design/11-world-and-setting.md) |
| 界面 | `gui/` | [12 美术与界面](../design/12-art-and-ui.md) |
| 行动与间歇 | `engine/catalog.py`、`engine/session.py` | [14 行动与间歇](../design/14-actions-and-interludes.md) |
| 线索与案件 | `engine/projects.py`、`content/data/cases/` | [15 线索与案件](../design/15-leads-and-cases.md) |
| 源质与旧日 | `engine/ascension.py`、`content/data/beyond/` | [16 源质与旧日](../design/16-sefirot-and-great-old-ones.md)、[17 支柱](../design/17-pillars-and-cosmic-limits.md) |
| 外神恩赐 | `engine/boons.py`、`content/data/boons/` | [18 恩赐与外神途径](../design/18-boons-and-outer-pathways.md) |
| 命运与隐秘界域 | `engine/causality.py`、`content/data/realms/` | [19 命运与隐秘界域](../design/19-fate-and-hidden-realms.md) |

所有引擎组件在 [`engine/assembly.py`](../src/engine/assembly.py) 里装配到一起；想知道某个组件依赖谁，从那里看起最快。总体设计见 [01 总纲](../design/01-overview.md)。

## 怎样忠于原著

- 内容文件里的 `sources` 字段记录每条设定的出处：原著章节、作者公开补充，或者“依名称深意推导”。
- 原著没写的配方、仪式、数值不作编造，界面标注“原著未载”，按通用规则结算。
- 原创的部分（比如各城市的匿名案件）在文件开头写明是原创，不改动原著人物与剧情。

## 测试与自动玩家

```bash
pip install -e ".[dev]"
```

```bash
ruff format --check . && ruff check . && mypy --strict src && pytest
```

- `tests/` 覆盖引擎各系统、内容校验、存档、界面展示层，以及用真实内容经展示层从开局走到终章的整局测试。
- 自动玩家（`src/simulation/`、`scripts/simulate.py`）用来批量跑完整人生，找出程序错误与走不通的流程；它不用来调整难度。

## 想动手改点什么

- **加一个事件**：在 `src/content/data/events/` 下合适的文件里新增一个 `[[events]]`，写明触发它的行动、地点与选项，跑一遍内容校验。
- **加一桩案件**：照着 `src/content/data/cases/` 里的任意一桩，写一个线索事件、一个 `[[projects]]` 和每个阶段的事件。
- **调一个数值**：在 `configs/default.toml` 里按小节找到它（开局、恢复、扮演、失控、晋升、检定、事件……）。

提交前请先读 [CONTRIBUTING.md](../CONTRIBUTING.md)。
