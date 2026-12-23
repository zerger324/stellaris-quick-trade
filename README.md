# Quick Trade | 快速交易

**0.4.6 · Stellaris v4.6.* · 简体中文 / English / Français / Русский / Español**

在市场输入一次资源提案，按贸易接受度比较各 AI 帝国，再点选帝国查看报价。默认仅查看，不会自动成交。

## 界面实机截图 / In-game screenshots

| 市场与报价排名 / Market | 交易明细 / Offer | 控制面板 / Settings |
| --- | --- | --- |
| [![市场与报价排名 / Market](docs/screenshots/market.png)](docs/screenshots/market.png) | [![交易明细 / Offer](docs/screenshots/offer.png)](docs/screenshots/offer.png) | [![控制面板 / Settings](docs/screenshots/settings.png)](docs/screenshots/settings.png) |

[English: Market](docs/screenshots/market_en.png) · [Offer](docs/screenshots/offer_en.png) · [Settings](docs/screenshots/settings_en.png)

## 安装与使用

**只启用下列一个版本**，两者都是完整模组，不是主体与补丁。工坊订阅后加入播放集即可，不需要 Python。

| 市场界面 | 模组与加载顺序 | 手动安装包 |
| --- | --- | --- |
| 原版 | Quick Trade \| 快速交易 | `quick_trade-0.4.6.zip` |
| UIOD | UI Overhaul Dynamic → Quick Trade \| 快速交易 (UI Overhaul Dynamic) | `quick_trade_uiod-0.4.6.zip` |

手动安装时，将压缩包中的模组目录及同名 `.mod` 文件放入 `文档/Paradox Interactive/Stellaris/mod/`。其他改写 `interface/market_view.gui` 的模组可能冲突。升级前备份存档并停用旧版，旧档设置和每月支付协定不保证继承。

1. **市场 → 快速交易**：左侧填我方提供，右侧填我方要求；右侧留空即赠礼。点击数字两侧箭头调整数量，悬停帝国查看双方估值。末列显示与我国的关系；「受惠的贸易协定」好感增量通常与接受度接近，不再重复展示。
2. **政策与法令 → 法令 → 快速交易：控制面板**：选择「仅查看」「单次支付」或「单次支付与每月支付」。取消勾选再启用可重开设置，取消法令不重置模式。
3. **点击帝国核对后确认**。单次支付按约定全额扣款，满仓溢出会损失。每月支付可选 10、20、30 年，切换模式不会取消已签协定。

**每月支付为实验功能**，可能出现结算错误或游戏漏洞。请先用存档副本测试。协定在「履约中」查看，不进入原版协议列表。联机同步尚未实测。

## English

Enter one offer in **Market → Quick Trade** and compare AI empires by trade acceptance. Hover over an empire for both valuations, then select it to review the offer. Leave demands empty for a gift. The last column shows bilateral relations instead of the trade opinion bonus, which usually tracks acceptance closely.

**Enable one edition only.** Use **Quick Trade | 快速交易** with the vanilla market. For UI Overhaul Dynamic, load **Quick Trade | 快速交易 (UI Overhaul Dynamic)** after UIOD, without the vanilla edition. Subscribe through the Workshop or put the chosen mod folder and matching `.mod` file in `Documents/Paradox Interactive/Stellaris/mod/`. No Python required. Other mods replacing `interface/market_view.gui` may conflict. Back up saves and disable the old edition before upgrading; previous settings and ongoing deals may not carry over.

Open **Edicts → Quick Trade: Control Panel** to choose **View only** (default), **Instant Transfer**, or **Instant Transfer and Monthly Transfer**. Toggle the edict off and on to reopen settings without resetting your choice. Transfers require confirmation. Instant transfers deduct the full amount even if storage overflows.

**Monthly transfers are experimental** and may contain bugs or exploits. Test on a copy of your save. Deals last 10, 20 or 30 years and continue after changing modes. Check **Active Deals**, not the vanilla agreements list. Multiplayer synchronization is unverified.

## 开发 / Development

默认自动查找 Steam 安装路径。需要覆盖时复制 `config.example.json` 为 `config.json`，填写本机路径。Steam paths are detected automatically. Use `config.json` for overrides.

```sh
python -B scripts/manage.py build
python -B scripts/manage.py verify
```

[功能规格 / Specification](docs/spec.md) · [开发与发布 / Build & release](docs/development.md) · [更新日志 / Changelog](CHANGELOG.md) · [MIT（仅原创部分 / original work only）](LICENSE)
