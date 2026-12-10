# ADR-0002：AI 审核 + 人工确认 + 风险分层 + 开放提交

- 状态：提议
- 日期：2026-12-10
- 文档来源：`robot-platform-architecture/ai-development/repo-template`（设计文档在架构仓，不在本仓）
- 决策者：架构组 / 平台组
- 相关：`AI-DEVELOPMENT.md`、`policy/risk-tiers.yaml`

## 背景

当前项目的代码集成是"项目拼接 + 补丁交付"：

- 没有统一契约、测试门禁、工具层；
- 代码评审依赖少数人；
- 外部贡献者需要管理员先建 issue，门槛高；
- 机器人控制/安全代码与文档/脚本没有区分风险。

目标：**开放提交（无需管理员 issue）+ AI 审核/测试 + 人工最终确认 + 风险分层**，同时不牺牲机器人安全。

## 决策

1. **采用风险分层**：T0 文档/测试、T1 工具/脚本、T2 运行时模块、T3 控制/安全、T4 安全/部署。
2. **AI 做审核，不做审批**：AI Triage / Review / Test Runner 输出 review/status check；最终由具体的人确认合入。
3. **所有 Tier 都需人类确认**；T0/T1 在 owner 于**当前提交**上 Approve 后可自动排队（`human-approved` 仅为结果标签）；T2 需 1 位模块 owner；T3 需 2 位 owner + HIL；T4 需 Security + Admin。
4. **开放提交**：PR 不需要管理员先建 issue；AI Triage 只建议补 issue，不阻塞。
5. **不可信输入**：PR 代码/描述/注释视为数据；AI 不执行 PR 代码；测试在无 secrets 沙箱跑。
6. **可追溯**：每次 AI 决策有 PR 评论、status check、merge receipt、日志。

## 后果

**正面：**
- 外部贡献者可以自由提交，减少管理员瓶颈；
- 低风险变更在 owner 确认后自动排队，缩短 lead time；
- 所有变更仍有人类最终确认；高风险有更强审批；
- 统一契约/测试/审计，便于规模化。

**负面：**
- 需要先建测试基础设施（契约、仿真、HIL）；
- AI review 有误报/漏报；
- 需要维护风险策略和 CODEOWNERS；
- 沙箱/HIL runner 有成本。

**缓解：**
- 先 T0/T1 试点，再扩 T2+；
- AI 多 reviewer + 静态分析 + 测试 + 人工兜底；
- 固定模型版本、回归评测集；
- 灰度/回滚。

## 备选方案

| 方案 | 为什么不选 |
|---|---|
| 所有 PR 人工审 | 瓶颈大，外部贡献难 |
| 所有 PR AI 自动合入 | 机器人安全代码不可接受 |
| 需要管理员 issue 才能提 PR | 门槛过高，阻碍开放贡献 |
| 只做 AI review，不做合并自动化 | 收益有限，owner 仍需手动排队 |
| 只做 CI，不做 AI review | 缺少语义/架构/安全审查 |

## 安全

- AI reviewer 无审批权、无 admin、无 push main。
- 任何合入都需人类确认；T3/T4 需要更强审批。
- 公网 PR 只跑沙箱/仿真；HIL 只跑受信任 PR。
- 沙箱无 secrets、网络默认关闭、资源限额。
- Prompt injection：PR 文本视为数据，系统提示隔离。
- 供应链：Dependabot、锁文件、SBOM、Sigstore。

## 参考

- `AI-DEVELOPMENT.md`
- `ARCHITECTURE.md`
- GitHub Rulesets / Merge Queue
- OWASP AISVS C10（MCP Security）
