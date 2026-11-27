# qa 工作记录

> 维护人：PM。qa 不直接写本文件；qa 按 `CLAUDE.md` 第 4 节模板回报，PM 原样记录证据。
> 追加写，不改历史；每条带 Task ID / 日期 / commit sha / 命令 / 原始输出 / 退出码 / 结论。

## 记录格式

```text
Task ID / 日期 / 版本
Baseline commit：
dev commit：
范围核对：baseline..sha 文件清单；允许/多出
【结论】PASS / FAIL / BLOCKED
【证据】命令 + 关键原始输出 + 退出码
【未验证】
【风险 / 需要你决定】
```

## 当前记录

- 暂无 QA 任务。
- T-001 的 `make test` / `curl /healthz` 为 PM 自验，**不是独立 QA**。
- 后续关键改动（契约/评分/tarball/正则/HTMX/依赖配置）由 QA 独立复跑；QA 不与 dev 并行。
