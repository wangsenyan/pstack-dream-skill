# pstack Dream Skill · v0.3.0

整合 **原版 pstack**（固定上游版本，保留源码）与跨 AGENT 可复用的每日反思机制。每天按 `schedule.dream_at`（默认 **05:00**）使用宿主原生 Scheduler 启动做梦，**反思结束后立即在同一次任务中**向该 AGENT 的当月专用会话汇报；用户通过宿主既有的认证机制逐项审批。未经验证和审批不得改动正式项目或规范。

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

在解压后的 ZIP 根目录执行：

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
| `pstack-dream:{agent_id}:nightly` | 每天按 `schedule.dream_at` | 宿主读取本 AGENT 新增工作记录 → 调用原版 pstack → 本 AGENT 沙箱实验 → 提案入账 → 立即生成报告 → 解析当月会话 → 宿主投递并记录实际消息 ID |

宿主以任务开始时的本地日期固定**汇报日期**，跨午夜时仍沿用该日期；投递通道按投递时的当前月份解析。`schedule.report_trigger` 固定为 `after-reflection`：反思结束后立即生成并发送报告，不等待固定钟点，不注册独立汇报任务。调度器必须回读唯一任务的实际 ID、启用状态、时间及时区。没有 Scheduler 则 `BLOCKED`，**不增加 cron、独立守护进程或第二套调度**。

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

输出 `PASS / BLOCKED / UNVERIFIED` 和证据：实际命令、退出码、来源 ID、消息 ID、版本、测试范围。只在**全部必需能力真实通过**时报告 `ACTIVE`，否则为 `PARTIAL` 或 `BLOCKED`。本包本身没有原生调度、真实会话 API、模型调用、宿主认证或 IAM 能力，不可仅运行本包单元测试就宣布跨宿主已验收。

## 2. 日常执行契约

夜间使用宿主原生事件采集器完成游标读取与敏感信息最小化，然后运行：

```bash
DREAM="$HOME/.agents/skills/dream-engine/dream.py"
python3 "$DREAM" --agent-home "<agent_home>" init
python3 "$DREAM" --agent-home "<agent_home>" ingest --file "<host-events.jsonl>"
python3 "$DREAM" --agent-home "<agent_home>" context
# 沙箱内使用原版 pstack 的 reflect/correct/architect/interrogate/prove-it-works 等生成提案
python3 "$DREAM" --agent-home "<agent_home>" stage \
  --proposal "inbox/<proposal>.json" --run-day "<report-YYYY-MM-DD>"
```

提案结构见 `dream-engine/references/proposal.schema.json`。`verification.status` 只能代表 **AGENT 自报结果**，其 `command`/`exit_code` 均不构成可信验证，宿主应执行独立复核。`rule` 类提案只能引用**已有的原生规范源 ID、版本及其宿主报告的使用者关系**，不能要求 Dream 自行写入规范文件。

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
- **强隔离：** `~/.agents/data/pstack/<host>/` 只定义逻辑组织；操作系统/宿主必须提供真实访问隔离。不能授予同一个无隔离的 AGENT 对多个实例的私有数据目录的读写权限，同时声称达到强隔离。
- **状态恢复：** 提案使用单文件原子记录；月度会话使用 OS 自动释放的锁。跨主机/跨进程调用仍需宿主对单个 AGENT 串行化；本包不实现数据库、云事务或消息通道。

原版来源：<https://github.com/cursor/plugins/tree/ab87fbc2134ca71833bfb23e44ac4cb398960053/pstack>。上游原始目录只做镜像，不因 Dream 改动而修改。项目许可证见 `LICENSE` 与 `vendor/pstack/LICENSE`。
