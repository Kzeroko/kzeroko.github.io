---
name: ktm2-changelog
description: >-
  Generate and audit KTM2 (剑与魔法2) player-facing game update announcements in
  src/data/ktm2changelog-wip.md by aggregating Codex, Claude Code, and
  Antigravity development logs, deduplicating to the final shipped state,
  verifying every Chinese in-game name against IsekaiExpansion/language_assemble
  and IsekaiCore, and matching the author's exact voice and formatting. Use when
  the user asks to write, compile, update, or polish a KTM2 changelog or release
  notes from coding-agent logs.
---

# KTM2 更新日志制作技能

面向仓库 `D:\Github Repo\kzeroko.github.io` 下的 [ktm2changelog-wip.md](../../../src/data/ktm2changelog-wip.md)，用于从多端 AI 开发记录中汇总、核验并撰写完全贴合项目作者口吻的游戏更新公告。

> 详细文风与术语对照见 [references/style-and-terms.md](./references/style-and-terms.md)；三端日志结构与过滤陷阱见 [references/log-sources.md](./references/log-sources.md)。

---

## 一、完整执行流程（6 步）

### 第 1 步：确定时间窗口与基线

1. 读取 `D:\Github Repo\kzeroko.github.io\src\data\ktm2changelog-wip.md` 顶部 2~3 条历史日志，确认：
   - 上一版发布日期、版本号格式（如 `V0.5.0 dev 1.22 -> beta 1.23` 或跨大版本 `V0.5.0 beta 1.23 -> V0.6.0`）
   - 当前最新的版式、用词习惯、结尾寄语和 CRLF 换行风格
2. 确定统计起点（用户指定的 `codex://threads/<id>` / 起始日期，或上一条日志日期之后）至当前时间。
3. **默认覆盖全部三个来源**（除非用户明确限定单源）：
   - **Codex**：`~/.codex/state_5.sqlite` + rollout `.jsonl` + **`~/.codex/attachments/` 粘贴附件**
   - **Claude Code**：`~/.claude/projects/*/*.jsonl`
   - **Antigravity**：本地 `ConversationService/ListConversations`（或 `~/.gemini/antigravity/brain/*`）+ `transcript_full.jsonl`
4. **范围过滤**：仅纳入异界系列与 KTM2 相关非视频记录（`IsekaiExpansion`、`IsekaiCore`、`IsekaiTweaks`、`IsekaiCuisine`、`IsekaiMelody`、`KTM2ConquestStructures`、`KTM2OfficialLauncher`、`KenToMahou2-TCOU`、`kzeroko.github.io` 等）；排除视频剪辑/美术工具项目（如 `AdobeWorkMaterials`、`ComfyUI` 等）。

### 第 2 步：运行脚本提取三端日志摘要

使用内置脚本一次性导出 Codex、Codex 粘贴附件、Claude Code 与 Antigravity 的结构化摘要（放到当前会话的 scratch 目录，**切勿写入站点仓库**）：

```powershell
python ".agents\skills\ktm2-changelog\scripts\extract_dev_logs.py" `
  --since 2026-12-14 `
  --anchor-thread 01a27178-eb4d-74d2-aea8-f16f40a7ec08 `
  --out "<scratch_dir>"
```

- 省略 `--anchor-thread` 时仅按 `--since`（北京时间 `UTC+8` 的 `00:00:00`）过滤。
- 若导出分片较多（如 15+ 线程），使用并行只读 `research` 子代理分别通读每个分片（`codex_part*.md`、`codex_attachments.md`、`claude_digest.md`、`agy_digest.md`），要求逐条输出：是否实际实装、最终状态、新增内容、修复与平衡、存档/模组/启动器影响。

### 第 3 步：去重、剔噪与合并终态

整理所有素材时严格执行以下筛选规则：

1. **只写已实装，不写纯设计稿**：
   - Antigravity / Codex 中仅做方案规划、输出 prompt 交接稿、或纯只读排查且后续未落盘修改的对话，**不计入更新日志**，避免重复计数或编造未实装内容。
   - 若某对话前半段只读排查、后半段实际落地了修复（常见于经济漏洞排查），只提取后半段实际修改内容。
2. **只写最终状态，不写同周期中间态**：
   - 同一发布周期内某系统若历经多轮调整/重做/调价/修自己新引入的 Bug，玩家从未接触过中间态，**只汇总最终实装形态**。
   - 不要在 `【🔧修复与调整】` 里写「修复了本次新增功能的某 Bug」或「下调了本次新增道具的价格」，应直接将其作为成品特性自然融入 `【✨新增内容】`。
3. **严格剔除非玩家向内容与敏感信息**：
   - 不写外部开发工具与内部维护（如 `KTM2AnimationStudio`、`KTM2EffekStudio`、`.agents/skills`、磁盘/Gradle 缓存清理、离线测试套/GameTest、内部 `buildN` 编号、站点文档构建）。
   - 不写类名、`Mixin`、`Service`、`Packet`、NBT 键名等源码实现细节。
   - **绝不泄露隐藏测试秘籍/作弊码**（如 `yuushawonaritai`、`cheatplz`）。
4. **核对开荒提示与启动器栏目**：
   - 若移除/替换了旧模组、改动世界生成（地形/洞穴/矿物/草药/城镇/龙巢）或有不保留兼容的底层数据结构重构，必须在 `注：` 写明**必须重新创建存档游玩**；否则据实写明是否需要新档或新区块生效。
   - 检查 `KTM2OfficialLauncher` 是否有本周期改动；无改动则 `【🚀启动器调整】` 固定写 `- 无。`。

### 第 4 步：强制核对全部游戏内正式中文名

**禁止凭英文 ID 或记忆顺手翻译任何游戏内名称。** 动笔前必须通过脚本核验日志中将出现的所有法术、状态效果、种族、职业、技艺、技能、战技、装备、物品、方块、地契、群系、结构、冒险者等阶、属性与界面标题：

```powershell
python ".agents\skills\ktm2-changelog\scripts\lookup_game_terms.py" celestial_dew spirit_mantle tanner lord_crystal
```

- 权威来源（只读，读取时必须使用 `utf-8-sig` 兼容 BOM）：
  1. `D:\Github Repo\IsekaiExpansion\language_assemble\categories\*\zh_cn.json`
  2. `D:\Github Repo\IsekaiCore\src\main\resources\assets\isekaicore\lang\zh_cn.json`
  3. 整合包悬赏/配方语言文件（如涉及）：`D:\Modrinth-Data\profiles\[1.20.1]KenToMahou2-TCOU\kubejs\assets\isekaiexpansion\lang\zh_cn.json`
- 高频踩雷对照表见 [references/style-and-terms.md](./references/style-and-terms.md)。

### 第 5 步：按作者口吻撰写并写入顶部

将新日志插入 `D:\Github Repo\kzeroko.github.io\src\data\ktm2changelog-wip.md` **第 1 行之前**，与上一版日期之间保留 **3 个空行**（CRLF 换行）。

核心写作硬规（详见 [references/style-and-terms.md](./references/style-and-terms.md)）：

- **结构固定**：日期 → `# KTM2剑与魔法2 ... 更新日志` → `注：...` → `【✨新增内容】` → `【🔧修复与调整】` → `【🚀启动器调整】` → 固定结尾寄语。
- **平铺条目**：全部使用单层 `- ` 列表，每条之间空 1 行；不用次级缩进列表或 `###` 子标题，同类内容用前缀归组（如 `【重大更新】`、`UI重构：`、`战斗与技能平衡：`、`地下城与...调整：`）。
- **术语括号**：游戏内专名统一使用半角引号 `｢｣`（如 `｢寰宇露滴｣`、`｢澄晶镇｣`、`｢踏风冶炼炉｣`）。
- **中英与数字连贯无多余空格**：中文与英文/数字/符号之间**不留空格**（正确：`无法通过CarryOn抱起方块`、`辞退了Mythic Metals`、`安装Backpacked时`、`造成690%武器伤害`、`3枚幽暗团块，留存30秒`；错误：`无法通过 CarryOn 抱起方块`、`追击 24 格内`）。仅英文多词专名内部保留空格（如 `Better Combat`、`Carry On 2.1.5`、`Bosses of Mass Destruction`）。
- **克制感叹号**：禁止在每条更新的首句都打 `！`。全篇除 `注：` 开荒提示（`！！`）与固定结尾寄语外，正文仅允许在极少数轻松收尾处保留 0~3 个 `！`，其余一律用 `。`、`，`、`；`。
- **零 AI Slop 与零翻译腔**：严禁使用 ` · `（带空格中点）串接短句；严禁「水伤害/大地伤害/拒死」等机翻错词；不写谜语人、不写宣传空话、不替作者拔高设计理念。

### 第 6 步：运行自动校验脚本并人工复查

写入后**必须**运行自动检查脚本：

```powershell
python ".agents\skills\ktm2-changelog\scripts\lint_changelog.py"
```

确认以下全部通过后再交付：
- [ ] 中英/中数边界零多余空格（仅多词英文专名内部允许空格）
- [ ] 零 ` · `（带空格中点）AI 拼接格式
- [ ] 感叹号数量受控（正文 ≤ 3 个）
- [ ] 零命中已知错译/机翻黑名单
- [ ] 全篇专名均已与 `language_assemble` / `IsekaiCore` 逐一核对
- [ ] 顶部版本号、日期、开荒 `注：`、3 个空行间隔与固定结尾寄语完整无误

---

## 二、高危踩雷速查

| 踩雷点 | 根因 | 正确做法 |
| --- | --- | --- |
| 漏掉 Codex 粘贴的长需求 | 长 prompt 存在 `~/.codex/attachments/<uuid>/*.txt`，不在 `.jsonl` 正文里 | `extract_dev_logs.py` 会自动抓取并汇总到 `codex_attachments.md`，必须阅读 |
| 漏掉 Claude Code 的 UI/特效/动作重构 | 许多 ModernUI、Effek 特效、动作动画在 Claude Code 会话完成 | 每次必须同步扫描 `~/.claude/projects/*/*.jsonl` |
| Claude 日志按文件 `mtime` 漏判/误判 | Claude 清理流程会批量更新旧文件 `mtime` | 必须按 `.jsonl` 内部消息的 `timestamp` 过滤，绝不信 `mtime` |
| Codex 拉出一堆旧线程和子代理 | 迁移会刷新 `updated_at`，且 `state_5.sqlite` 混有 `subagent` | 仅取 `attached_thread_parent_id IS NULL` 且 `thread_source IN ('user', NULL)`，按 `created_at`/`recency_at` 筛选 |
| 凭英文直译出假中文名 | 如把 `celestial_dew` 译成「苍穹之露」（真名 **｢寰宇露滴｣**） | 任何游戏内名词写入前必须跑 `lookup_game_terms.py` |
| `json.load` 读取 `language_assemble` 报错 | 部分语言文件含 UTF-8 BOM | 读写语言 JSON 一律使用 `encoding='utf-8-sig'` |
| 中文夹英文被空格割裂 | 模型习惯加中英盘古空格 | 正文彻底去掉中英/中数间空格，像 `无法通过CarryOn抱起方块` 一样连贯 |
| 通篇感叹号与 AI 腔 | 每条 `【重大更新】` 都以 `！` 结尾显得像营销号 | 平实句号陈述事实，仅保留作者自然的半口语与零星调侃 |
| PowerShell 5.1 运行 `python -c` 引号被吞 | Windows PowerShell 5.1 剥离内嵌双引号 | 复杂逻辑始终执行 `.py` 脚本文件，不用超长 `python -c` |
