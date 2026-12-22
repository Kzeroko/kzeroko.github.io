# 三端开发日志数据源与提取陷阱说明

本机（Windows）的三个 AI 编码助手日志路径与格式各异，漏查任一端或按错字段过滤都会导致重大遗漏或噪音污染。

---

## 1. Codex（`C:\Users\PC\.codex\`）

### 数据位置
- **主索引数据库**：`C:\Users\PC\.codex\state_5.sqlite`（只读打开 `file:...?mode=ro`）
- **会话逐行日志**：`threads.rollout_path` 指向 `C:\Users\PC\.codex\sessions\YYYY\MM\DD\rollout-...-<uuid>.jsonl`（路径带 `\\?\` 前缀，Python 读取前需剥离 `\\?\`）
- **粘贴长文本附件**：`C:\Users\PC\.codex\attachments\<uuid>\已粘贴的文本.txt`

### 过滤与解析规则
1. **排除子代理与后台审查线程**：
   - `attached_thread_parent_id IS NULL`
   - `thread_source = 'user' OR thread_source IS NULL`（过滤 `subagent`、`guardian_review`）
2. **时间过滤绝不能只看 `updated_at`**：
   - Codex 迁移或打开旧线程会刷新 `updated_at`，但 `created_at` 与 `recency_at` 反映真实对话活跃时间。
   - 指定了锚点线程（如 `codex://threads/01a27178-eb4d-74d2-aea8-f16f40a7ec08`）时，以其 `created_at` 作为下界；否则使用目标起始日期 `00:00:00+08:00` 筛选 `created_at >= cutoff OR recency_at >= cutoff`。
3. **提取消息**：
   - 用户消息：`type == 'response_item'` & `payload.type == 'message'` & `role == 'user'`，剔除 `# AGENTS.md`、`<environment_context>`、`<permissions instructions>`、`<collaboration_mode>`、`<skill>` 等系统包装。
   - 助手结论：`role == 'assistant'` 且 `payload.phase == 'final_answer'`（或 `phase is None`），并补充 `event_msg / task_complete.last_agent_message` 去重。
4. **必抓粘贴附件（高危陷阱！）**：
   - Codex 桌面端长粘贴文本在 `.jsonl` 中只会出现 `# Files pasted by the user: ... C:\Users\PC\.codex/attachments/<uuid>/已粘贴的文本.txt`。
   - 必须正则提取这些 `.txt` 路径并读取全文，否则极易漏掉多点长需求（例如单条线程最终回复仅用一行概括 7 个独立大功能）。

---

## 2. Claude Code（`C:\Users\PC\.claude\projects\`）

### 数据位置
- 按项目路径编码分目录，如 `C:\Users\PC\.claude\projects\D--Github-Repo-IsekaiExpansion\*.jsonl`。
- 只读顶层 `*.jsonl`（不含嵌套子目录的 subagent 日志）。

### 过滤与解析规则
1. **绝不能用文件 `mtime` 过滤（高危陷阱！）**：
   - Claude 的本地清理/同步任务会批量修改数月前旧 `.jsonl` 的文件修改时间（`mtime`）。
   - **必须解析 `.jsonl` 内部 `type in ('user', 'assistant')` 记录的 ISO `timestamp` 字段**，与目标起始 UTC 时间（北京时间 `00:00` 减 8 小时）比较。
2. **项目过滤**：
   - 纳入与 KTM2 / 异界系列相关的非视频项目目录（如 `IsekaiExpansion`、`IsekaiCore`、`IsekaiTweaks`、`IsekaiCuisine`、`IsekaiMelody`、`KTM2ConquestStructures`、`KTM2OfficialLauncher`、`KenToMahou2-TCOU`、`kzeroko.github.io`）。
   - 排除 `AdobeWorkMaterials`、`ComfyUI`、`WorldDict`（除非有直接进游戏的改动）。
3. **消息去噪**：
   - Claude 的 `type == 'user'` 既包含真人提问，也包含大量 `tool_result` 返回和 `isMeta: true` 的系统消息，以及上下文压缩生成的 `This session is being continued... Summary:`。
   - 仅保留含非空 `text` 且非 `<local-command` / `<command-name>` 的真实用户提示，以及每轮末尾非 `tool_use`（或长总结文本）的助手最终答复。

---

## 3. Antigravity（`ConversationService` + `C:\Users\PC\.gemini\antigravity\brain\`）

### 数据位置
- **元数据索引**：优先调用本地 `ConversationService/ListConversations`（读取环境变量 `ANTIGRAVITY_LS_ADDRESS` 与 `ANTIGRAVITY_CSRF_TOKEN`）获取全部对话的 `id`、`createTime`、`updateTime`、`annotations.title`、`state.summary`；无环境变量时退回扫描 `C:\Users\PC\.gemini\antigravity\brain\<uuid>` 目录。
- **完整记录**：`C:\Users\PC\.gemini\antigravity\brain\<uuid>\.system_generated\logs\transcript_full.jsonl`（若不存在则回退 `transcript.jsonl`）。

### 过滤与解析规则
1. **排除当前正在写日志的会话本身**（`ANTIGRAVITY_CONVERSATION_ID`）及视频制作无关会话。
2. **提取消息**：
   - `type == 'USER_INPUT'` → `content`
   - `type == 'PLANNER_RESPONSE'` → `response`（优先无 `tool_calls` 的最终可见答复）
3. **严格甄别落盘状态（高危陷阱！）**：
   - 许多 Antigravity 对话定位为「仅设计 / 写给 Codex 的交接 Prompt」或「先只读检查不修改」。
   - 必须通读全部轮次，确认哪些会话实际编辑了代码/数据/语言文件/KubeJS，哪些只是纯设计稿（如已在后续 Codex 线程落地，切勿双倍计数或误把未采用草案写进公告）。
