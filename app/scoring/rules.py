"""Scoring rule mapping for V1.

The detector layer only emits facts.  This module maps a fact finding to the
dimension, severity, points, and user-readable reason used by the policy.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath

from app.core.schemas import Dimension, FileContext, Finding, Severity

ENV_TEMPLATE_FILES = frozenset(
    {".env.example", ".env.sample", ".env.template"}
)
ENV_TEMPLATE_MESSAGE = "`.env.example` 中可能包含疑似真实的密钥，请确认。"


@dataclass(frozen=True)
class RuleEffect:
    dimension: Dimension
    severity: Severity
    points: int
    reason: str
    cap_key: str | None = None
    cap: int | None = None
    rationale: str | None = None


_PATH_EFFECTS = {
    FileContext.SOURCE: (
        Severity.HIGH,
        15,
        45,
        "源码中的绝对路径在其他机器或 CI 上不可复现。",
    ),
    FileContext.CONFIG: (
        Severity.MEDIUM,
        10,
        30,
        "配置中的绝对路径在其他机器或 CI 上不可复现。",
    ),
    FileContext.DOCS: (
        Severity.LOW,
        3,
        9,
        "文档中的绝对路径示例可能无法直接使用。",
    ),
    FileContext.TEST: (
        Severity.LOW,
        3,
        9,
        "测试中的绝对路径可能在其他环境失效。",
    ),
    FileContext.CI: (
        Severity.LOW,
        3,
        9,
        "CI 配置中的绝对路径可能在其他环境失效。",
    ),
    FileContext.BUILD: (
        Severity.LOW,
        3,
        9,
        "构建配置中的绝对路径可能在其他环境失效。",
    ),
    FileContext.UNKNOWN: (
        Severity.MEDIUM,
        10,
        30,
        "发现无法确认上下文的绝对路径。",
    ),
}

_README_SECTION_EFFECTS = {
    "install": (Severity.MEDIUM, 25, "README 缺少安装说明。"),
    "usage": (Severity.MEDIUM, 25, "README 缺少使用说明。"),
    "config": (Severity.MEDIUM, 15, "README 缺少配置说明。"),
    "license": (Severity.LOW, 10, "README 缺少 License 说明。"),
    "examples": (Severity.LOW, 5, "README 缺少示例或截图。"),
}

_LOW_PATH_CONTEXTS = frozenset(
    {
        FileContext.DOCS,
        FileContext.TEST,
        FileContext.CI,
        FileContext.BUILD,
    }
)
_SECRET_CRITICAL_KINDS = frozenset(
    {"private_key", "akid", "sk", "bearer"}
)


def _secret_kind(finding: Finding) -> str:
    for tag in finding.tags:
        if tag.startswith("kind:"):
            return tag[5:].lower()
    return ""


def _is_env_template(finding: Finding) -> bool:
    if finding.rule_id != "secrets.pattern" or finding.file is None:
        return False
    name = PurePosixPath(finding.file).name.lower()
    return name in ENV_TEMPLATE_FILES


def _readme_section_effect(finding: Finding) -> RuleEffect | None:
    tags = set(finding.tags)
    for section in ("install", "usage", "config", "license"):
        if section in tags:
            severity, points, reason = _README_SECTION_EFFECTS[section]
            return RuleEffect(
                Dimension.DOCS,
                severity,
                points,
                reason,
            )
    if tags & {"examples", "screenshot", "screenshots"}:
        severity, points, reason = _README_SECTION_EFFECTS["examples"]
        return RuleEffect(
            Dimension.DOCS,
            severity,
            points,
            reason,
        )
    return None


def _paths_effect(finding: Finding) -> RuleEffect:
    severity, points, cap, reason = _PATH_EFFECTS.get(
        finding.context, _PATH_EFFECTS[FileContext.UNKNOWN]
    )
    if finding.context in _LOW_PATH_CONTEXTS:
        cap_key = "paths:low"
    else:
        cap_key = f"paths:{finding.context.value}"
    return RuleEffect(
        Dimension.PORTABILITY,
        severity,
        points,
        reason,
        cap_key=cap_key,
        cap=cap,
    )


def resolve_rule(finding: Finding) -> RuleEffect | None:
    """Map one finding to a scoring effect, or ``None`` if ignored."""
    rule_id = finding.rule_id

    if rule_id == "readme.missing":
        return RuleEffect(
            Dimension.DOCS,
            Severity.HIGH,
            70,
            "仓库缺少 README，新贡献者难以了解项目。",
        )
    if rule_id == "readme.missing_section":
        return _readme_section_effect(finding)

    if rule_id == "deps.no_manifest":
        return RuleEffect(
            Dimension.BUILD,
            Severity.HIGH,
            40,
            "缺少依赖清单或构建定义。",
        )
    if rule_id == "deps.parse_error":
        return RuleEffect(
            Dimension.BUILD,
            Severity.HIGH,
            30,
            "依赖清单无法解析。",
        )
    if rule_id == "deps.no_lockfile":
        return RuleEffect(
            Dimension.BUILD,
            Severity.MEDIUM,
            15,
            "依赖清单存在但缺少锁文件。",
        )

    if rule_id == "startup.no_run":
        return RuleEffect(
            Dimension.BUILD,
            Severity.HIGH,
            30,
            "缺少可在 Linux/CI 使用的运行命令。",
        )
    if rule_id == "startup.no_install":
        return RuleEffect(
            Dimension.BUILD,
            Severity.MEDIUM,
            15,
            "缺少依赖安装命令。",
        )
    if rule_id == "startup.no_env_docs":
        return RuleEffect(
            Dimension.BUILD,
            Severity.MEDIUM,
            15,
            "缺少环境变量说明。",
        )

    if rule_id == "windows.only_start":
        return RuleEffect(
            Dimension.PORTABILITY,
            Severity.HIGH,
            30,
            "启动方式仅覆盖 Windows，Linux/CI 无法按仓库内容启动。",
        )
    if rule_id == "windows.script":
        if "cross_platform_alt" in finding.tags:
            return RuleEffect(
                Dimension.PORTABILITY,
                Severity.LOW,
                5,
                "存在 Windows 专用脚本，但已有跨平台替代方式。",
            )
        return None

    if rule_id == "paths.absolute":
        return _paths_effect(finding)

    if rule_id == "secrets.pattern":
        if _is_env_template(finding):
            return RuleEffect(
                Dimension.SECURITY,
                Severity.MEDIUM,
                10,
                ENV_TEMPLATE_MESSAGE,
                rationale=ENV_TEMPLATE_MESSAGE,
            )
        if _secret_kind(finding) in _SECRET_CRITICAL_KINDS:
            return RuleEffect(
                Dimension.SECURITY,
                Severity.CRITICAL,
                80,
                "发现高置信度凭据特征，可能已泄露。",
            )
        return RuleEffect(
            Dimension.SECURITY,
            Severity.HIGH,
            25,
            "发现疑似高置信度凭据特征。",
        )
    if rule_id == "secrets.env_committed":
        return RuleEffect(
            Dimension.SECURITY,
            Severity.CRITICAL,
            80,
            "提交的 .env 文件包含非占位值。",
        )
    if rule_id == "secrets.env_placeholder":
        return RuleEffect(
            Dimension.SECURITY,
            Severity.MEDIUM,
            10,
            ".env 文件已入库，但只包含占位值。",
        )

    return None
