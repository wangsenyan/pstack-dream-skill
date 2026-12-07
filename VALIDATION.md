# v0.3.0 验收记录

代码基线：`pstack-dream-skill-v0.2.0.zip`，使用 v0.3.0 整改后的独立副本运行测试。测试环境：当前容器 Python 3.13；未连接真实 Codex / Workbuddy / Doubao / Zcode 宿主会话及其 IAM。

| 验证命令 | 结果 | 覆盖范围 |
|---|---|---|
| `python3 scripts/verify.py` | PASS | 原版 pstack 200 文件 Git SHA、60 顶层 Skill；整个方案包 SHA256 完整性 |
| `python3 -m unittest discover -s dream/tests -v` | PASS · 10 tests | 账本隔离范围、无规范创建、提案幂等、文件摘要、原生规范引用、无自行授权、反馈历史保留、报告稳定性 |
| `python3 -m unittest discover -s scripts/tests -v` | PASS · 9 tests | 原版路径解析、重复安装、相同/不同内容复用、旧版冲突、原生配置、月度会话、实例隔离 |
| `python3 -m py_compile dream/*.py scripts/*.py` | PASS | Python 语法 |

**验证限定：** 以上仅是当前容器内的单元/集成测试，不证明跨 OS 用户的实际权限隔离，也不证明任何具体宿主支持注册定时任务、创建月度会话、发送晨报或执行可信审批。不同 AGENT 复用同一规范的使用者元数据由宿主提供，本版只校验提案的格式及归属约束，不鉴别元数据真实性。

**不能宣称通过的项：** 真实宿主端到端 `ACTIVE`、原生 Scheduler、实际会话投递、OS/IAM 强隔离、可信审批与生产变更应用；逐项标记 `UNVERIFIED`，缺失宿主接口时为 `BLOCKED`。

**额外 ZIP 解压烟测：PASS**。在全新临时目录中解压已生成的 ZIP，安装 60 个原版 Skill 及 Dream、验证原版 README 相对链接、初始化 Codex 私有空间与当月会话、入账一项未经独立验证的提案、生成日期晨报；未产生 `_shared` 或私有规范文件，状态如实为 `PARTIAL`。当前环境没有真实宿主 Scheduler、IAM 或会话发送接口，因此未将模拟结果视为真实端到端激活。
