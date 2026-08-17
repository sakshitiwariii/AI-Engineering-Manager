import json
import time
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from agents.llm_client import LLMClient


class BaseAgent(ABC):
    name: str = "base_agent"
    prompt: str = ""

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm = llm_client or LLMClient()

    @abstractmethod
    def output_schema(self) -> type[BaseModel]:
        raise NotImplementedError

    def build_context(self, static_analysis: dict, prior_outputs: dict[str, Any] | None = None) -> str:
        context = {
            "static_analysis": static_analysis,
            "prior_outputs": prior_outputs or {},
        }
        return json.dumps(context, indent=2, default=str)[:50000]

    async def run(self, static_analysis: dict, prior_outputs: dict[str, Any] | None = None) -> dict[str, Any]:
        start = time.perf_counter()
        user_content = f"Static Analysis Context:\n{self.build_context(static_analysis, prior_outputs)}"
        result = await self.llm.structured_completion(
            system_prompt=self.prompt,
            user_content=user_content,
            output_model=self.output_schema(),
            agent_name=self.name,
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return {"data": result.model_dump(), "execution_time_ms": elapsed_ms}


class LanguagePercent(BaseModel):
    language: str
    percentage: float


class ProjectAnalyzerOutput(BaseModel):
    summary: str
    project_type: str
    frameworks: list[str] = Field(default_factory=list)
    languages: dict[str, float] = Field(default_factory=dict)
    database: str = "unknown"
    deployment: list[str] = Field(default_factory=list)
    folder_structure_assessment: str = ""


class ArchitectureOutput(BaseModel):
    score: float = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class SecurityIssue(BaseModel):
    title: str
    severity: str
    file: str = "unknown"
    description: str
    fix: str


class SecurityOutput(BaseModel):
    severity: str
    issues: list[SecurityIssue] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class PerformanceIssue(BaseModel):
    title: str
    severity: str = "medium"
    file: str = "unknown"
    description: str
    recommendation: str


class PerformanceOutput(BaseModel):
    score: float = Field(ge=0, le=100)
    issues: list[PerformanceIssue] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class QualityIssue(BaseModel):
    title: str
    severity: str = "medium"
    file: str = "unknown"
    description: str
    recommendation: str


class CodeQualityOutput(BaseModel):
    score: float = Field(ge=0, le=100)
    issues: list[QualityIssue] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class DocumentationOutput(BaseModel):
    score: float = Field(ge=0, le=100)
    missing_sections: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class TestingOutput(BaseModel):
    score: float = Field(ge=0, le=100)
    coverage_estimate: float = Field(ge=0, le=100, default=0)
    missing_tests: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class DependencyOutput(BaseModel):
    score: float = Field(ge=0, le=100)
    outdated_packages: list[str] = Field(default_factory=list)
    unused_packages: list[str] = Field(default_factory=list)
    security_concerns: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class DevOpsOutput(BaseModel):
    score: float = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class AggregatorScores(BaseModel):
    architecture: float = Field(ge=0, le=100)
    security: float = Field(ge=0, le=100)
    performance: float = Field(ge=0, le=100)
    quality: float = Field(ge=0, le=100)
    testing: float = Field(ge=0, le=100)
    documentation: float = Field(ge=0, le=100)
    devops: float = Field(ge=0, le=100)


class PriorityFixOutput(BaseModel):
    title: str
    severity: str
    category: str
    description: str
    recommendation: str


class FutureImprovementOutput(BaseModel):
    title: str
    category: str
    description: str
    impact: str


class ReportAggregatorOutput(BaseModel):
    executive_summary: str
    overall_score: float = Field(ge=0, le=100)
    scores: AggregatorScores
    priority_fixes: list[PriorityFixOutput] = Field(default_factory=list)
    future_improvements: list[FutureImprovementOutput] = Field(default_factory=list)
