# Contributing

## 开放提交

- **不需要管理员先建 issue**：直接 fork、改、提 PR。
- `Linked issue` 是可选字段；大改动/歧义时 AI 会建议补一个，但不阻塞提交。
- 任何人都可以评论、提建议、开 PR。

## 流程

1. Fork 仓库，从 `main` 建分支：`feat/<short-name>`、`fix/<short-name>`。
2. 提交时签名：`git commit -s`（DCO）。
3. 推送并开 PR；填写 PR 模板（改了什么、为什么、测试、风险自评）。
4. AI Triage 会在几分钟内打风险标签、给摘要。
5. CI 跑 lint / unit / contract / security。
6. AI Review Panel 给 review；T2+ 等模块 owner。
7. AI 审核完成后，由具体 owner 在**当前提交**上提交 GitHub Approve；T0/T1 拿到原生 Approve 后才允许自动排队，T2+ 按 Tier 审批。`human-approved` 只是结果标签，不参与合入判定。

## 提交要求

- **Signed commits**：`git config commit.gpgsign true` 或平台支持的签名方式。
- **DCO**：每个 commit 带 `Signed-off-by`。
- **测试**：新增/修改逻辑必须有测试；没有测试的运行时改动不会进 T0/T1。
- **契约**：改接口必须升版本，并更新 `module.yaml` / schema。
- **模型/数据**：登记 registry，附 hash、指标、许可证。
- **文档**：改行为要更新 `README.md` / `AGENTS.md`。

## 风险分层

| Tier | 路径 | 合入 |
|---|---|---|
| T0 | docs / tests / 格式 | AI + 1 owner 确认；确认后可自动排队 |
| T1 | tools / scripts / data / UI | AI + 1 owner 确认；确认后可自动排队 + canary |
| T2 | perception / skills / cognition | AI + 1 owner |
| T3 | control / safety / arms / grippers | AI + 2 owner + HIL |
| T4 | security / deploy / CI / secrets | Security + Admin |

- **所有 Tier 都必须由具体的人确认合入；AI 只给建议。**
- 路径决定初始 Tier；标签可升级，不能随意降级。
- T3/T4 需要更强审批，永不自动排队。

## Review SLA

- T0/T1：AI 审核 ≤ 30 分钟；owner 确认 ≤ 1 个工作日；确认后可自动排队。
- T2：owner ≤ 2 个工作日。
- T3：owner + safety ≤ 3 个工作日。
- T4：security + admin ≤ 3 个工作日。

## 人工确认

- 所有合入都需要具体的人确认；AI 结论只是建议。
- owner 在 GitHub 上对**当前提交**提交 Approve；T0/T1 才允许自动排队。推新提交或撤销审批后，旧 Approve 自动失效。
- `human-approved` 由 `merge-after-human.yml` 自动打的结果标签，只作展示，不能作为合入依据。
- AI 发现 blocker 时，owner 可以打 `ai-override` 覆盖，但要在 PR 里写明理由。

## 申诉

- 认为 AI 误判：在 PR 评论 `@<module-owner>`，附理由。
- T0/T1 的 owner 可以覆盖 AI 结论；T2+ 仍走人工审批。
- 恶意/spam PR 会被限流或关闭。

## 安全披露

- 发现漏洞不要开公开 issue；按 `SECURITY.md` 私下报告。
- 不要在 PR 里放密钥、Token、内网地址、客户数据。

## 行为准则

- 参与即同意 `CODE_OF_CONDUCT.md`。
- 对事不对人；review 聚焦代码与证据。
