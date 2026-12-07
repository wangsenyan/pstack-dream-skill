# pstack Dream Skill · v0.3.0

整合 **原版 pstack**（固定上游版本，保留源码）与跨 AGENT 可复用的每日反思机制。每天按 `schedule.dream_at`（默认 **05:00**）使用宿主原生 Scheduler，针对**昨天会话中用户显式提出的问题和纠正**执行既有反思流程，**结束后立即在同一次任务中**向该 AGENT 的当月专用会话汇报；用户通过宿主既有的认证机制逐项审批。未经验证和审批不得改动正式项目或规范。

**唯一安装入口是本 README 第 1 节。** 把 ZIP 交给 AGENT，只需说：**“阅读 README.md，按安装与启用章节完成安装和验收。”** 不要要求用户再次口头指定本包已有的默认值。

## 1. 安装与启用（AGENT 必须按顺序执行）

### 1.1 读取配置并识别宿主

先读取 `config/defaults.json`。这是所有**默认配置值**的单一事实来源；README 定义流程，不是第二份配置。默认包括：

| 配置 | 默认 | 责任主体 |
|---|---|---|
| Skill 目录 | `~/.agents/skills` | 安装器：已安装则校验复用，绝不覆盖 |
| 私有运行目录 | `~/.agents/data/pstack/{host}/` | Dream 记录数据；同宿主多实例使用 `instances/{instance}` |
| 调度 | 每天 05:00 反思，结束后立即汇报 | **宿主原生 Scheduler**，仅一个任务 |
| 时区 | 宿主本地时区 | 宿主提供可信时区信息 |
| 会话通道 | 首次绑定当前活动会话、每自然月一条 | 宿主负责会话创建与消息发送，Dream 仅登记 ID |
| 规范 | AGENT 原生规范机制 | 不建立第二套共享或私有规范体系 |
| 夜间上限 | 60 分钟，晨报最多 3 项 | 宿主停止执行，Dream 保存当前结果 |
| 审批 | 宿主认证的人类逐项审批 | Dream 账本**不能**签发授权 |

从宿主**可信接口**读取：`host_id`、必要时 `instance_id`、当前真实会话 ID、原生调度能力、时区、任务/反馈来源、沙箱及权限模型、技能发现机制、规范发现接口。不能从聊天正文猜测 ID，不能向用户索取已明确的默认参数。

### 1.2 校验并安装原版 pstack 与 Dream

先确认当前宿主实际发现技能的目录。下文 `~/.agents/skills` 为默认示例；使用其他目录时，安装与 `setup.py` 均传入相同的 `--skills-dir`，日常命令也使用实际安装路径。已有原版 pstack 时先核对其来源和可调用性，不为自动激活另装同名副本。

在解压后的 ZIP 根目录执行；目标目录不同于默认值时，在两条安装命令后追加 `--skills-dir "<host-skills-dir>"`：

```bash
python3 scripts/verify.py
python3 scripts/install.py --plan
python3 scripts/install.py
```

- 包内为未修改的 pstack 原始文件；原版 `SKILL.md`、playbook、文档及运行脚本按校验清单保留。根目录 `vendor/UPSTREAM_SCOPE.md` 说明精确镜像范围。
- 安装器在 `~/.agents/skills/.pstack-upstream/` 保留 pstack 原始目录树，并给缺失的顶层技能创建相对软链接 `~/.agents/skills/<skill> -> .pstack-upstream/skills/<skill>`。原版相对链接因此从实际原始位置解析，不修改 Skill 内容。
- 已有、内容一致的技能**复用**；内容不一致的已有 pstack 技能**保留并标记待验证**；已存在冲突的 Dream 版本或无效 Skill **阻断安装**，不得覆盖、删除或声称兼容。
- 如果宿主**不识别软链接 Skill**，优先用宿主原生技能根目录注册指向 `.pstack-upstream/skills/`；无法注册或无法实际调用则标记 `BLOCKED`。不要为了使安装命令成功而复制失效的平铺技能并冒称原版完整可用。
- 若返回 `PARTIAL`，必须完成已有不同版本的真实兼容性验证；不能仅凭名称相同宣布 `ACTIVE`。

本包不负责修改已安装技能版本。若检测到旧版 `dream-engine`，保留旧版，先输出版本对比、影响范围和升级申请，获批准后再按宿主原生技能管理机制执行替换并回归；不要绕过安装器强行覆盖。

#### 1.2.1 按宿主启用 pstack 日常工程流程

安装与启用包含本节的日常任务路由配置。由执行安装的 AGENT 将下面的激活条款合并到**当前宿主已生效的原生规范入口**，使后续开发任务无需用户重复输入 `/poteto-mode`。`install.py` 仅安装技能文件，`setup.py` 仅初始化 Dream 数据，两者不会写入激活条款。日常激活与 Dream 定时反思分别验收。

先识别宿主、版本、规则作用域和实际安装目录，再选择入口。只配置当前宿主，不遍历修改其他宿主。沿用已有统一规范正本及引用关系，不复制、迁移业务规则，不新增第二套规范目录。若既有统一入口已包含等效策略，直接复用；若需宿主适配，仅补充该宿主的加载和调用方式。遵守原生规范的编辑权限和共享范围，不将安装授权扩展为任意改写公共规则。

| 安装宿主 | 自动加载入口 | pstack 的使用方式 |
|---|---|---|
| Codex | 当前生效的 `AGENTS.md` 加载链。核对 `CODEX_HOME`、`AGENTS.override.md` 和项目层级，避免写入被覆盖或未加载的文件 | 使用宿主已登记的技能名称与原生入口；没有可用的程序化调用入口时，按规则读取实际安装的 `poteto-mode/SKILL.md`。不把 `$技能名` 当成 shell 命令 |
| Cursor | 已有 User Rules 或当前项目中始终加载的 `.cursor/rules/*.mdc`。使用项目规则时核对 `alwaysApply: true` | 使用已安装插件或技能的原生入口；需要持续使用时可使用宿主提供的 Custom Mode，但不能将只对当前对话生效的模式当成全局激活 |
| Claude Code | 当前版本实际加载的 `CLAUDE.md`、原生 rules，或已启用支持的 `AGENTS.md`。已有统一正本时沿用其原生引用，不能假定所有版本都自动读取 `AGENTS.md` | 先读原版 [Claude Code 适配文档](vendor/pstack/docs/harness/claude-code.md)。其约定是用 `Read` 读取技能再执行，多数 pstack 技能不能由 `Skill` 工具调用。插件安装时用户显式命令为 `/pstack:poteto-mode`；文件安装以实际登记名为准 |
| 豆包、WorkBuddy、ZCode 及其他宿主 | 通过该宿主实际能力确认持久指令或项目规范入口，不猜测文件名、规则目录或注册 API | 支持原生技能调用则按其契约调用，否则仅在宿主允许时读取原版文件。没有持久加载入口时，只能当前会话使用，自动激活标记 `BLOCKED` |

定位已安装的原版 pstack 根目录，确认其中的 `skills/poteto-mode/SKILL.md` 和相对引用均可读取。本包默认根目录为 `~/.agents/skills/.pstack-upstream/`；原生插件安装以宿主返回的位置为准。保留上游 `disable-model-invocation` 等元数据，不通过修改原版技能来强行开启隐式调用。自动路由来自宿主加载的规范条款，不是宿主凭技能描述自行猜测。若宿主禁止读取或调用，则报告该能力不可用。

将以下条款按实际路径和宿主适配方式写入选定入口。以 `pstack 日常工程流程` 章节识别并更新已有条款，不重复追加，不覆盖其他内容。

##### pstack 日常工程流程

收到开发任务后，先读取当前生效的项目规范，再判断任务类型、目标、影响范围和验收标准。单点文案、明确的机械替换等简单任务可直接完成并做相称验证；涉及行为变化、设计取舍、多模块影响或根因不明的任务，读取已安装原版 `skills/poteto-mode/SKILL.md`，再按下表路由。

| 任务类型 | 原版入口 | 类型 |
|---|---|---|
| 问题调查 | `skills/poteto-mode/playbooks/investigation.md` | Playbook |
| 技术设计 | `skills/architect/SKILL.md`；需要通过实验验证取舍时再读 `skills/poteto-mode/playbooks/prototype.md` | Skill，按需使用 Prototype Playbook |
| 功能开发 | `skills/poteto-mode/playbooks/feature.md` | Playbook |
| Bug 修复 | `skills/poteto-mode/playbooks/bug-fix.md` | Playbook |
| 重构 | `skills/poteto-mode/playbooks/refactoring.md` | Playbook |
| 性能优化 | `skills/poteto-mode/playbooks/perf-issue.md` | Playbook |
| PR 审查 | `skills/interrogate/SKILL.md` | Skill |

表中路径相对于已定位的原版 pstack 根目录。其他任务按 `poteto-mode` 的原版路由处理，不另编一套流程。

1. 遵循用户当前任务范围、宿主权限及项目原有业务、架构和技术规范。激活 pstack 不扩大写入、发布、部署或对外发送权限。
2. 涉及修改时，优先根因修复和最小必要变更。验证应提供实际命令、结果或产物证据，区分已验证、推断和未验证。
3. 只读调查、方案讨论和 PR 审查不修改项目代码，不自动进入实现、提交或 PR 发布。确需运行实验时遵守当前授权，在隔离临时目录生成可丢弃产物，不改生产源码；明确禁止任何写入时不运行写入型实验。
4. 简单机械修改可跳过复杂的多 Agent 流程。非简单任务按原版流程及宿主能力执行；原版工具、模型或代理类型不可用时，仅使用已验证的宿主等价能力，说明降级及未完成步骤。缺少关键能力时报告阻断，不冒充完成多模型审查。
5. 保留现有 AGENT 规范体系，不复制或迁移规则。优先遵循对应宿主适配约定；宿主支持且允许原生 Skill 调用时使用原生入口，否则按允许的方式读取原版文件。不得虚构工具、模型或验证结果。

##### 自动激活验收

回读原生规则入口，确认条款只出现一次、原有内容保留、安装路径有效。按宿主要求重载规则或开启新会话，在隔离样例项目中验证：不点名 pstack 的非简单开发请求会加载 `poteto-mode` 并选对入口；只读调查不改项目文件；简单机械任务不强制展开多 Agent 流程。记录实际加载的规则源、技能路径、所选入口和文件差异。重复安装后复查条款未重复。

只有实际加载与路由均通过才报告日常自动激活 `PASS`。只写入规则、只读到技能文件或仅在安装会话里执行成功，均不足以证明后续会话自动激活，应标记 `UNVERIFIED`。缺少持久入口或必要访问权限则标记 `BLOCKED`。这不替代第 1.7 节的 Dream 调度、隔离和消息投递验收。

宿主依据：[Codex 指令加载](https://developers.openai.com/codex/guides/agents-md/)、[Cursor 规则](https://cursor.com/docs/context/rules)、[Claude Code 规则加载](https://code.claude.com/docs/en/memory)与[技能调用控制](https://code.claude.com/docs/en/skills)。安装时以当前宿主版本、实际工具契约和加载结果核对这些入口。

### 1.3 初始化独立运行空间

由宿主取得真实 ID 后运行，示例参数只是占位：

```bash
python3 scripts/setup.py --host-id "<trusted-host-id>" \
  --current-session "<verified-active-session-id>" \
  --timezone "<host-timezone-or-host>" \
  --month "<verified-host-local-YYYY-MM>"
```

可选 `--instance-id "<trusted-instance-id>"`，仅在同一宿主存在多个需隔离的实例时使用。未知真实会话 ID 时可省略 `--current-session`，但通道必须报告 `unbound`，不能认为晨报可投递。

默认数据目录为 `~/.agents/data/pstack/{host}/`；多实例为 `~/.agents/data/pstack/{host}/instances/{instance}/`。该目录只包含 Dream 产生的数据：`config.json`、`channels.json`、`events.jsonl`、`proposals/`、`reviews/`、`experiments/`、`reports/`、`memory/`。

**绝不创建** `_shared/`、`common.md`、`rules.md`，也不复制宿主规范。所有现有规则的**权威位置和生效逻辑归宿主所有**。如果遗留 v0.2 的共享/私有规范文件，不要自动删改；列为历史残留，由所有者核对是否仍被引用后处理。

### 1.4 通过宿主原生机制发现规范与实际使用关系

调用宿主已有机制确定：规范源唯一标识、版本/摘要、实际引用它的 AGENT 集合、来源权限与可修改接口。**同一规范源有多个实际使用者才是公共规范**；只有当前 AGENT 使用才是私有规范；“内容具有通用性”**不是**判定依据。不同 AGENT 各自独立维护相同文本，也不是一个共享源。

Dream 只提交规范原位修改提案；共享源在正式改动前需要检查受影响的使用者，未知使用关系则阻断变更。Dream 不读取其他 AGENT 的任务、聊天或私有文件来查证使用关系。不添加任何自建规则目录、发布命令或规范版本中心。

### 1.5 复用宿主 Scheduler，注册一个稳定任务

通过**宿主已有 Scheduler** 查询或注册以下任务，使用稳定键避免重装时重复创建：

| 原生任务键（示意） | 时间 | 执行内容 |
|---|---|---|
| `pstack-dream:{agent_id}:nightly` | 每天按 `schedule.dream_at` | 宿主采集昨日显式问题及关联背景 → 确定目标问题 → 调用原版 pstack → 本 AGENT 沙箱实验 → 绑定问题来源并提案入账 → 立即生成报告 → 解析当月会话 → 宿主投递并记录实际消息 ID |

宿主以任务开始时的本地日期固定**汇报日期**，跨午夜时仍沿用该日期；投递通道按投递时的当前月份解析。`schedule.report_trigger` 固定为 `after-reflection`：反思结束后立即生成并发送报告，不等待固定钟点，不注册独立汇报任务。调度器必须回读唯一任务的实际 ID、启用状态、时间及时区。没有 Scheduler 则 `BLOCKED`，**不增加 cron、独立守护进程或第二套调度**。

**问题范围：** 复盘日期为汇报日期的前一自然日，按宿主真实 IANA 时区计算。例如 12 月 7 日运行只选取 12 月 6 日当地 00:00 至 12 月 7 日 00:00 之前用户明确提出的问题、纠正和不满意之处。由宿主核对原始消息，将同一问题的多次反馈归为同一 `issue_id`，保留各条消息的时间、原话和来源。已解决的问题仍可复盘；模型推测的潜在风险、普通成功记录及自动化日志不能自行成为目标问题。

围绕目标问题执行原有分析、方案评估、沙箱验证、提案和审批流程。允许读取跨日背景、追查相关模块，但每次扩展都要说明与目标问题的直接关系。不因本次复盘开展全仓、全技能或全规则排查，不将独立新问题顺带纳入提案。没有目标时不主动找新问题，仍按既有流程报告；来源不完整时说明限制，不能将空列表解释为已确认没有问题。

夜间工作仅使用本 AGENT 工作记录与其已有工具权限；实际模型推理、pstack 调用、沙箱和测试由宿主执行。达到预算或失败时保存真实结果，并在同一次任务的收尾阶段立即汇报已完成部分及失败原因，不虚构完成项。

**旧双任务配置迁移：** 先保存现有配置和原生任务定义，确认没有旧任务正在运行。通过宿主原生 Scheduler 停用并移除本 AGENT 的 `pstack-dream:{agent_id}:morning`，将已有 `nightly` 原位更新为上表完整流程，保留现有 `dream_at` 与时区。然后在该 AGENT 的 `config.json` 中删除 `schedule.report_at`，设置 `schedule.report_trigger` 为 `after-reflection`，重新运行初始化。初始化遇到旧配置会明确报错并保留原文件，不静默迁移。回读确认该 AGENT 仅有一个任务，并验证反思结束后实际投递；任一步失败均不宣称迁移完成。

### 1.6 绑定并轮换月度会话

使用 `<agent_home>` 的**真实绝对路径**：

```bash
python3 "$HOME/.agents/skills/dream-engine/channels.py" \
  --agent-home "<agent_home>" resolve --month "<YYYY-MM>"
```

首次安装已由 `setup.py` 将当前活动会话的真实 ID 绑定为当月通道（如果宿主提供）。同月始终复用。若返回 `requires-host-session`：首次启用可由宿主从当前活动会话获得真实 ID；下一个月必须通过宿主原生能力创建新会话并登记：

```bash
python3 "$HOME/.agents/skills/dream-engine/channels.py" \
  --agent-home "<agent_home>" bind --month "<YYYY-MM>" \
  --source host-created --session-id "<host-verified-new-session-id>"
```

首次绑定使用 `--source active`；非首次月份只允许 `host-created`。会话 ID 必须由宿主验证归属，不能使用标题、假 ID 或别的 AGENT 会话。反思结束后的即时投递由宿主完成；报文必须按 `{agent_id}:{report_day}:{report_sha256}` 进行幂等去重，记录真实消息 ID。通道创建/投递失败仅保存报告并标记 `BLOCKED`，不改用其他通道。

### 1.7 用真实证据验收，不以安装成功代替启用成功

用本 AGENT 的隔离测试事件运行一次模拟做梦：`ingest → context → 原版 pstack 分析 → 沙箱实验 → stage → report`。独立检查：

1. `verify.py` 对所有已打包原版文件校验通过，pstack 与 Dream Skill 均可被**当前宿主实际调用**；原版相对文档能打开。
2. 重复安装和初始化不覆盖已存在的有效文件，不重复注册定时任务。
3. Dream 运行不创建公共/私有规范文件；规范发现使用宿主当前引用关系，修改前能列出所有已知受影响 AGENT。
4. 不同 AGENT 的原始事件、实验、提案和通道记录隔离。**由实际 OS 用户、沙箱、容器或 IAM 测试跨 AGENT 读写被拒绝**；同一用户下的不同目录不能算强隔离。
5. 仅一个原生任务存在并回读确认；反思结束后同一次执行立即发送报告到本月绑定会话，有真实消息 ID；旧版独立汇报任务已移除。
6. 提案不能通过 Dream CLI 自行授权；宿主认证审批、可信测试结果及产物版本绑定应在**应用时再次验证**。未知使用者的共享规范不得生效。
7. 输入包含昨日问题、更早的问题及无关记录时，只选中昨日显式问题。同问题反馈合并、关联背景可跨日，每项新提案都能追溯到选中问题；超出上下文容量应明确报错，不静默丢弃。无目标或来源不完整均不启动无关排查。

输出 `PASS / BLOCKED / UNVERIFIED` 和证据：实际命令、退出码、来源 ID、消息 ID、版本、测试范围。只在**全部必需能力真实通过**时报告 `ACTIVE`，否则为 `PARTIAL` 或 `BLOCKED`。本包本身没有原生调度、真实会话 API、模型调用、宿主认证或 IAM 能力，不可仅运行本包单元测试就宣布跨宿主已验收。

## 2. 日常执行契约

夜间使用宿主原生事件采集器读取昨日明确问题及其关联背景，按 [事件与范围契约](dream/references/operations.md#issue-scope-and-event-contract) 提供原始消息依据并最小化敏感信息。采集游标用于去重，不能替代日期筛选，也不能因消息已采集而遗漏昨天的问题。固定运行开始日期后执行：

```bash
DREAM="$HOME/.agents/skills/dream-engine/dream.py"
python3 "$DREAM" --agent-home "<agent_home>" init
python3 "$DREAM" --agent-home "<agent_home>" ingest --file "<host-events.jsonl>"
python3 "$DREAM" --agent-home "<agent_home>" context \
  --run-day "<report-YYYY-MM-DD>" --timezone "<host-IANA-timezone>"
# 仅围绕选中问题，在沙箱内使用原版 pstack 分析、评估和验证后生成提案
python3 "$DREAM" --agent-home "<agent_home>" stage \
  --proposal "inbox/<proposal>.json" --run-day "<report-YYYY-MM-DD>" \
  --timezone "<host-IANA-timezone>"
```

配置已有具体时区时可省略 `--timezone`；配置为 `host` 时必须由宿主传入真实 IANA 时区，不猜执行机器时区。两条命令复用同一个 `--run-day`，由 CLI 推导昨日日期，不在跨午夜或重试时重新取当前日期。

提案结构见 `dream-engine/references/proposal.schema.json`。新提案的 `source_event_ids` 必须引用选中问题的事件 ID，普通背景和其他日期的问题不能替代。程序只验证日期和引用关系；问题是否确为用户提出、背景是否相关、方案是否偏题仍由宿主结合原始会话核验。`verification.status` 只能代表 **AGENT 自报结果**，其 `command`/`exit_code` 均不构成可信验证，宿主应执行独立复核。`rule` 类提案只能引用**已有的原生规范源 ID、版本及其宿主报告的使用者关系**，不能要求 Dream 自行写入规范文件。

反思结束后在同一次任务中立即执行，随后由宿主发送消息：

```bash
python3 "$DREAM" --agent-home "<agent_home>" report \
  --day "<report-YYYY-MM-DD>" --limit 3
```

输出报告路径和稳定 SHA256；宿主用这些生成投递幂等键。报告按日期过滤，不重复汇报历史。没有成果时如实呈现零成果。用户的审批、修改、拒绝或暂缓，须由宿主**认证**、绑定提案与工件摘要，再由宿主原有规则/代码发布系统执行；Dream 不提供 `authorize`、`publish-rule`、`apply` 命令。

审批后如需供反思使用，可通过 `record-feedback` 将**宿主回传的审核记录引用**写入本 AGENT 的追加式账本；该记录是**审计线索，不是授权凭据**。旧审批不会覆盖，且 Dream CLI 无权据此正式应用。详见 `dream-engine/references/operations.md`。

## 3. 校验、边界与升级

```bash
python3 scripts/verify.py
python3 -m unittest discover -s dream/tests -v
python3 -m unittest discover -s scripts/tests -v
python3 -m py_compile dream/dream.py dream/channels.py scripts/*.py
```

- **上游范围：** `vendor/pstack/` 原版 200 文件、60 顶层 Skill，MIT License，固定源提交见 `vendor/UPSTREAM_SCOPE.md`；省略原版 `statechart` 的 443 个开发测试/样例，不冒充完整 643 文件仓库镜像。
- **迁移 v0.2：** 不覆盖旧版 `dream-engine` 或历史配置。需先经用户批准升级、备份原目录、验证新的 v0.3 布局和旧提案兼容性。v0.3 可以只读旧 `proposals/` + `proposal-meta/`；不自动重写历史审批与规范，不自动删除遗留 `_shared` / `rules.md`。若仅拿 ZIP 要求安装，发现旧版时保持 `BLOCKED` 并呈现差异和迁移方案。
- **问题范围升级：** 按第 1.2 节更新已安装 Dream，并原位更新宿主现有任务的事件采集和命令参数，不新增任务。旧无分类事件保留但不自动纳入目标；宿主必须从原始会话重新核对来源，不能补造时间或用户原话。新事件使用新的消息级 ID，不覆盖旧事件。旧提案可继续报告和审核，显示未绑定问题来源；只有新提案必须满足 `source_event_ids` 约束。
- **强隔离：** `~/.agents/data/pstack/<host>/` 只定义逻辑组织；操作系统/宿主必须提供真实访问隔离。不能授予同一个无隔离的 AGENT 对多个实例的私有数据目录的读写权限，同时声称达到强隔离。
- **状态恢复：** 提案使用单文件原子记录；月度会话使用 OS 自动释放的锁。跨主机/跨进程调用仍需宿主对单个 AGENT 串行化；本包不实现数据库、云事务或消息通道。

原版来源：<https://github.com/cursor/plugins/tree/ab87fbc2134ca71833bfb23e44ac4cb398960053/pstack>。上游原始目录只做镜像，不因 Dream 改动而修改。项目许可证见 `LICENSE` 与 `vendor/pstack/LICENSE`。
