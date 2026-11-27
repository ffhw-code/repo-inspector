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

## T-005 V1 Step 2 冻结契约

- 日期：2026-11-27
- 版本：V1 核心版
- Baseline commit：`478f5b4`
- dev commit：`910801954c5ae076a91bf9eb6a83a1cb3c08e82d`
- 范围核对：`478f5b4..9108019` 仅 `app/core/__init__.py`、`app/core/schemas.py`、`app/fixtures/demo_report.json`、`tests/unit/test_contracts.py` 四个新增文件；均在允许清单内，无多出

【结论】PASS

【证据】
- `git status --short` → 无输出，退出码 0
- `git log -1 --format=%H` → `910801954c5ae076a91bf9eb6a83a1cb3c08e82d`，退出码 0
- `git diff --name-status 478f5b4..HEAD` → 4 行，全部 `A`
- `.venv/bin/pytest tests/unit/test_contracts.py -q` → `11 passed in 0.17s`，退出码 0
- `make test` → `13 passed, 1 warning in 0.61s`，退出码 0
- demo 校验 → `9c4fb46386a18c91012c3c50a4a540854e25c542 49 Grade.D 6 7`，退出码 0；JSON `"grade": "D"`
- 契约逐项对照 DESIGN 1.3.1–1.3.8 一致；demo 六 CheckId 全覆盖、checks 原始 findings `severity=null`、顶层已评分、扣分自洽、critical 封顶 49；无完整密钥/PEM 正文；无 skip/xfail/改断言

【未验证】未启动服务、未打开浏览器（本任务无 UI 改动）；真实分析流程尚未实现
【风险 / 需要你决定】无阻塞项；`field_validator` 与 `ANALYZER_VERSION` 复用 `app/config.py` 为事实备注，不构成 FAIL
