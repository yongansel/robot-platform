# Releases

每次发布生成 `<release-id>.yaml`，模板见设计包的 `templates/RELEASE.md`。

规则：

- 不可变 tag；生产不用 `latest`。
- manifest 记录：git SHA、镜像 digest、契约版本、工具版本、模型/数据版本、配置版本、迁移、`rollback_to`。
- `rollback_to` 必须指向上一个已验证可用的 release。
- canary 通过后再全量；失败按 manifest 回退。
