# 快速交易 · 开发与发布

以下命令从项目根目录执行。玩家不需要 Python。两个版本共用源码和游戏内标识，不要一起加载。

## 目录与配置

| 目录 | 用途 |
| --- | --- |
| `src/`、`assets/` | 生成器、界面模板与原始素材。版本号以 `src/build.py` 为准。 |
| `tests/`、`scripts/` | 离线验证、结算测试和管理命令。 |
| `mod/quick_trade/` | 原版市场界面的完整模组。 |
| `mod/quick_trade_uiod/` | UI Overhaul Dynamic 市场界面的完整模组。 |
| `docs/` | [功能规格](spec.md)、本说明及[中文](workshop_zh.bbcode)和[英文](workshop_en.bbcode)工坊介绍。 |
| `releases/` | 版本归档。自动历史保留 5 个版本；需长期留存的版本手动放入 `releases/manual/`，不占自动保留名额。 |
| `RecycleBin/` | 历史资料及回收内容，不作为构建输入或发行内容。 |

使用 Python 3.10+ 标准库。默认探测 Steam 库及系统文档路径，必要时复制 `config.example.json` 为 `config.json`，只保留需覆盖的路径。本机配置不随源码分发。构建和验证默认针对两版；只装原版时可加 `--target vanilla`，仅构建适配版则加 `--target uiod`。

- `game`：群星安装根目录，包含 `common/`、`interface/` 等。
- `uiod`：UI Overhaul Dynamic 根目录（Steam 工坊项目 `1623423360`），不是整个工坊目录。
- `documents`：玩家文档中的 `Paradox Interactive/Stellaris` 根目录，不包含末尾的 `mod/`。

## 构建与测试

```sh
python -B scripts/manage.py build
python -B scripts/manage.py verify
```

修改源码或模板后重新构建，不直接编辑 `mod/` 产物。游戏脚本使用 UTF-8 无 BOM，本地化使用 UTF-8 BOM。两种语言保持键、占位符、颜色和换行一致。更新原版或 UIOD 后，优先核对 `interface/market_view.gui` 的市场入口以及原版外交条件和资源估值参数。

本机安装任选一条，先退出游戏和启动器：

```sh
python -B scripts/manage.py install --target vanilla
python -B scripts/manage.py install --target uiod
```

本机安装通过外部 `.mod` 的 `path` 直接指向项目产物，不复制模组目录。迁移工程后重新安装。安装后在启动器播放集中只启用所选版本，UIOD 版排在 UI Overhaul Dynamic 之后。此后构建会改变本机加载的文件，重建前先退出游戏。

## 实机验收

离线通过不代表游戏已加载或多人同步正常。两版分别使用存档副本验证：

1. 检查启动日志、市场标签和面板。连点只留下一个面板；关闭后可重开。切换中英文检查资源名、红色选项与悬停提示。
2. 暂停时连续取消并重新启用控制面板法令，检查三种模式、旧报价失效和读档保存。仅查看时不能成交。
3. 同日、同对象、同提案对照原版外交窗口。示例：100 异星天然气换 100 能量币。比较双方估值、接受度和市场价，不把某一存档的分数当成固定答案。检查关系等级、首滚、翻页、刷新和排名变化后的国家对应关系。
4. 单次确认前后核对双方资源与好感，覆盖赠礼、重复点击、余额不足和满仓。每月支付检查次月首期、模式切换后继续履行、空间不足及交战终止。联机需另测两名玩家同时操作。

## 发行

```sh
python -B scripts/manage.py release
```

发行前同步版本号、[更新日志](../CHANGELOG.md)和玩家说明。检查 `releases/0.4.0/` 下的 `quick_trade-0.4.0.zip`、`quick_trade_uiod-0.4.0.zip` 与 `source-0.4.0.zip`。前两个是独立模组，最后一个是源码快照，不用于游戏安装。

工坊每次只提交所选模组目录，不上传整个工程、外部本机入口或源码快照。核对名称、依赖和封面，分别使用中英文介绍。MIT 仅覆盖项目原创部分；涉及原版、UIOD 或其他第三方内容的分发需遵守相应许可。
