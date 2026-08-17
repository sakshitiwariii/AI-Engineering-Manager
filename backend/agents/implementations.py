import json
import time
from typing import Any

from agents.base import (
    ArchitectureOutput,
    BaseAgent,
    CodeQualityOutput,
    DependencyOutput,
    DevOpsOutput,
    DocumentationOutput,
    PerformanceOutput,
    ProjectAnalyzerOutput,
    ReportAggregatorOutput,
    SecurityIssue,
    SecurityOutput,
    TestingOutput,
)
from prompts.templates import (
    ARCHITECTURE_AGENT_PROMPT,
    CODE_QUALITY_AGENT_PROMPT,
    DEPENDENCY_AGENT_PROMPT,
    DEVOPS_AGENT_PROMPT,
    DOCUMENTATION_AGENT_PROMPT,
    PERFORMANCE_AGENT_PROMPT,
    PROJECT_ANALYZER_PROMPT,
    REPORT_AGGREGATOR_PROMPT,
    SECURITY_AGENT_PROMPT,
    TESTING_AGENT_PROMPT,
)


class ProjectAnalyzerAgent(BaseAgent):
    name = "project_analyzer"
    prompt = PROJECT_ANALYZER_PROMPT

    def output_schema(self):
        return ProjectAnalyzerOutput


class ArchitectureAgent(BaseAgent):
    name = "architecture"
    prompt = ARCHITECTURE_AGENT_PROMPT

    def output_schema(self):
        return ArchitectureOutput


class SecurityAgent(BaseAgent):
    name = "security"
    prompt = SECURITY_AGENT_PROMPT

    def output_schema(self):
        return SecurityOutput

    def _deterministic_issues(self, static_analysis: dict) -> list[SecurityIssue]:
        security_scan = static_analysis.get("security_scan", {})
        severity_map = {
            "secret": "critical",
            "sql_injection": "high",
            "unsafe_code": "medium",
        }
        fix_map = {
            "secret": "Remove hardcoded secret, rotate credentials, use environment variables or a secrets manager",
            "sql_injection": "Use parameterized queries or an ORM; never interpolate user input into SQL",
            "unsafe_code": "Replace unsafe pattern with a secure alternative and validate all inputs",
        }
        issues: list[SecurityIssue] = []
        seen: set[tuple[str, str]] = set()
        for finding in security_scan.get("findings", []):
            category = finding.get("category", "unknown")
            file_path = finding.get("file", "unknown")
            issue_type = finding.get("type", "security_issue")
            key = (file_path, issue_type)
            if key in seen:
                continue
            seen.add(key)
            issues.append(
                SecurityIssue(
                    title=issue_type.replace("_", " ").title(),
                    severity=severity_map.get(category, "low"),
                    file=file_path,
                    description=finding.get("snippet", "Potential security issue detected"),
                    fix=fix_map.get(category, "Review and remediate this finding"),
                )
            )
        return issues

    def _overall_severity(self, issues: list[SecurityIssue]) -> str:
        order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        if not issues:
            return "low"
        return max(issues, key=lambda i: order.get(i.severity.lower(), 0)).severity

    async def run(
        self, static_analysis: dict, prior_outputs: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        start = time.perf_counter()
        deterministic = self._deterministic_issues(static_analysis)
        user_content = (
            f"Static Analysis Context:\n{self.build_context(static_analysis, prior_outputs)}\n\n"
            f"Deterministic Security Scan Results ({len(deterministic)} findings):\n"
            f"{json.dumps([i.model_dump() for i in deterministic], indent=2)}\n\n"
            "Explain risks, prioritize issues, and suggest fixes. "
            "Do not remove deterministic findings; you may add context or additional issues."
        )
        llm_result = await self.llm.structured_completion(
            system_prompt=self.prompt,
            user_content=user_content,
            output_model=self.output_schema(),
            agent_name=self.name,
        )
        merged: dict[tuple[str, str], SecurityIssue] = {
            (issue.file, issue.title): issue for issue in deterministic
        }
        for issue in llm_result.issues:
            key = (issue.file, issue.title)
            if key not in merged:
                merged[key] = issue
            elif len(issue.description) > len(merged[key].description):
                merged[key] = issue
        final_issues = sorted(
            merged.values(),
            key=lambda i: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(i.severity.lower(), 4),
        )
        output = SecurityOutput(
            severity=self._overall_severity(final_issues),
            issues=final_issues,
            recommendations=llm_result.recommendations,
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return {"data": output.model_dump(), "execution_time_ms": elapsed_ms}


class PerformanceAgent(BaseAgent):
    name = "performance"
    prompt = PERFORMANCE_AGENT_PROMPT

    def output_schema(self):
        return PerformanceOutput


class CodeQualityAgent(BaseAgent):
    name = "code_quality"
    prompt = CODE_QUALITY_AGENT_PROMPT

    def output_schema(self):
        return CodeQualityOutput


class DocumentationAgent(BaseAgent):
    name = "documentation"
    prompt = DOCUMENTATION_AGENT_PROMPT

    def output_schema(self):
        return DocumentationOutput


class TestingAgent(BaseAgent):
    name = "testing"
    prompt = TESTING_AGENT_PROMPT

    def output_schema(self):
        return TestingOutput


class DependencyAgent(BaseAgent):
    name = "dependency"
    prompt = DEPENDENCY_AGENT_PROMPT

    def output_schema(self):
        return DependencyOutput


class DevOpsAgent(BaseAgent):
    name = "devops"
    prompt = DEVOPS_AGENT_PROMPT

    def output_schema(self):
        return DevOpsOutput


class ReportAggregatorAgent(BaseAgent):
    name = "report_aggregator"
    prompt = REPORT_AGGREGATOR_PROMPT

    def output_schema(self):
        return ReportAggregatorOutput

    def build_context(self, static_analysis: dict, prior_outputs: dict | None = None) -> str:
        context = {
            "agent_outputs": prior_outputs or {},
            "static_analysis_summary": {
                "languages": static_analysis.get("filesystem", {}).get("languages", {}),
                "security_findings": static_analysis.get("security_scan", {}).get("finding_count", 0),
                "docker": static_analysis.get("docker", {}),
                "github": static_analysis.get("github", {}),
            },
        }
        return json.dumps(context, indent=2, default=str)[:50000]
