# 上游镜像范围与忠实性声明

- 源仓库：`https://github.com/cursor/plugins/tree/main/pstack`
- 固定提交：`ab87fbc2134ca71833bfb23e44ac4cb398960053`（2026-12-05）
- Git 树：`defc4895e1ba72b7192d051a9560ee9d0c6ad363`
- 已内置：原版根文件、agents、assets、automations、docs，**全部 60 个顶层技能**及运行时脚本/引用（200 文件）。全部实际字节均以 Git blob SHA-1 校验，无内容改写。
- 未内置：`skills/statechart/scripts/test/` 的 443 个开发测试与样例文件（包括 corpus），不是运行 Dream 或加载 pstack Skills 的必要条件。
- 上游 pstack 的原始 MIT License 已原样保存于 `vendor/pstack/LICENSE`。

如需完整、包含上游全部 643 文件的开发版，可联网获取这一固定提交并补充省略的 `skills/statechart/scripts/test/` 文件。不要假称本 ZIP 是上游 Git 子树的字节级完整副本。
