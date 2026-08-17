import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from asgiref.sync import sync_to_async

from agents.implementations import (
    ArchitectureAgent,
    CodeQualityAgent,
    DependencyAgent,
    DevOpsAgent,
    DocumentationAgent,
    PerformanceAgent,
    ProjectAnalyzerAgent,
    ReportAggregatorAgent,
    SecurityAgent,
    TestingAgent,
)
from api.exceptions import AnalysisError, NotFoundError
from api.models import AgentOutput, AnalysisResult, AnalysisStatusChoices
from tools.static_analysis import StaticAnalysisRunner

logger = logging.getLogger(__name__)


# ORM Sync helpers
@sync_to_async
def get_analysis_by_id(analysis_id: UUID) -> AnalysisResult | None:
    try:
        return AnalysisResult.objects.get(id=analysis_id)
    except AnalysisResult.DoesNotExist:
        return None


@sync_to_async
def update_analysis_status(
    analysis_id: UUID,
    status: str,
    progress: int,
    step: str,
    error_message: str | None = None,
    static_analysis: dict | None = None,
    completed: bool = False,
) -> AnalysisResult:
    analysis = AnalysisResult.objects.get(id=analysis_id)
    analysis.status = status
    analysis.progress = progress
    analysis.current_step = step
    if error_message is not None:
        analysis.error_message = error_message
    if static_analysis is not None:
        analysis.static_analysis = static_analysis
    if status == AnalysisStatusChoices.SCANNING and not analysis.started_at:
        analysis.started_at = datetime.now(timezone.utc)
    if completed:
        analysis.completed_at = datetime.now(timezone.utc)
    analysis.save()
    return analysis


@sync_to_async
def save_agent_output(analysis_id: UUID, agent_name: str, output_data: dict, execution_time_ms: int) -> AgentOutput:
    analysis = AnalysisResult.objects.get(id=analysis_id)
    return AgentOutput.objects.create(
        analysis_result=analysis,
        agent_name=agent_name,
        output_data=output_data,
        execution_time_ms=execution_time_ms,
    )


class AnalysisOrchestrator:
    PARALLEL_AGENTS = [
        ArchitectureAgent,
        SecurityAgent,
        PerformanceAgent,
        CodeQualityAgent,
        DocumentationAgent,
        TestingAgent,
        DependencyAgent,
        DevOpsAgent,
    ]

    def __init__(self) -> None:
        self.static_runner = StaticAnalysisRunner()

    def run_analysis(self, analysis_id: UUID, repo_path: Path) -> dict[str, Any]:
        """Runs the entire analysis flow in async context."""
        return asyncio.run(self._run_analysis_async(analysis_id, repo_path))

    async def _run_analysis_async(self, analysis_id: UUID, repo_path: Path) -> dict[str, Any]:
        analysis = await get_analysis_by_id(analysis_id)
        if not analysis:
            raise NotFoundError("Analysis", analysis_id)

        try:
            # Step 1: Static scan (filesystem, AST, security patterns)
            await update_analysis_status(
                analysis_id, AnalysisStatusChoices.SCANNING, 12, "Scanning repository files"
            )
            static_analysis = await asyncio.to_thread(self.static_runner.run, repo_path)
            await update_analysis_status(
                analysis_id,
                AnalysisStatusChoices.STATIC_ANALYSIS,
                22,
                "Static analysis complete",
                static_analysis=static_analysis,
            )

            # Step 2: Project overview agent
            await update_analysis_status(
                analysis_id, AnalysisStatusChoices.RUNNING_AGENTS, 28, "Identifying project type"
            )
            project_agent = ProjectAnalyzerAgent()
            project_result = await project_agent.run(static_analysis)
            await save_agent_output(
                analysis_id,
                project_agent.name,
                project_result["data"],
                project_result["execution_time_ms"],
            )

            # Step 3: Parallel specialist agents with per-agent progress updates
            await update_analysis_status(
                analysis_id, AnalysisStatusChoices.RUNNING_AGENTS, 35, "Running AI analysis agents"
            )
            prior_outputs = {"project_analyzer": project_result["data"]}
            agent_outputs = await self._run_parallel_agents(
                static_analysis, prior_outputs, analysis_id
            )

            for name, output in agent_outputs.items():
                await save_agent_output(
                    analysis_id,
                    name,
                    output["data"],
                    output["execution_time_ms"],
                )

            all_outputs = {**prior_outputs, **{k: v["data"] for k, v in agent_outputs.items()}}

            # Step 4: Aggregate into final report
            await update_analysis_status(
                analysis_id, AnalysisStatusChoices.AGGREGATING, 88, "Generating final report"
            )
            aggregator = ReportAggregatorAgent()
            report_result = await aggregator.run(static_analysis, all_outputs)
            await save_agent_output(
                analysis_id,
                aggregator.name,
                report_result["data"],
                report_result["execution_time_ms"],
            )

            await update_analysis_status(
                analysis_id,
                AnalysisStatusChoices.COMPLETED,
                100,
                "Analysis complete",
                completed=True,
            )

            return {
                "static_analysis": static_analysis,
                "agent_outputs": all_outputs,
                "report": report_result["data"],
            }
        except Exception as exc:
            logger.exception("analysis_failed", extra={"analysis_id": str(analysis_id), "error": str(exc)})
            try:
                await update_analysis_status(
                    analysis_id,
                    AnalysisStatusChoices.FAILED,
                    0,
                    "Analysis failed",
                    error_message=str(exc),
                )
            except Exception:
                pass
            raise AnalysisError(f"Analysis failed: {exc}") from exc

    async def _run_parallel_agents(
        self, static_analysis: dict, prior_outputs: dict[str, Any], analysis_id: UUID | None = None
    ) -> dict[str, dict]:
        agents = [agent_cls() for agent_cls in self.PARALLEL_AGENTS]
        total = len(agents)
        completed_count = 0
        outputs: dict[str, dict] = {}
        lock = asyncio.Lock()

        # Progress range for this phase: 35% → 85% spread across agents
        AGENT_START = 35
        AGENT_END = 85

        agent_labels = {
            "architecture": "Analyzing architecture",
            "security": "Scanning for security issues",
            "performance": "Evaluating performance",
            "code_quality": "Checking code quality",
            "documentation": "Reviewing documentation",
            "testing": "Assessing test coverage",
            "dependency": "Auditing dependencies",
            "devops": "Evaluating DevOps practices",
        }

        async def run_agent(agent) -> tuple[str, dict]:
            nonlocal completed_count
            result = await agent.run(static_analysis, prior_outputs)
            async with lock:
                completed_count += 1
                if analysis_id is not None:
                    pct = AGENT_START + int((completed_count / total) * (AGENT_END - AGENT_START))
                    step_label = agent_labels.get(agent.name, f"Running {agent.name} agent")
                    try:
                        await update_analysis_status(
                            analysis_id,
                            AnalysisStatusChoices.RUNNING_AGENTS,
                            pct,
                            step_label,
                        )
                    except Exception:
                        pass
            return agent.name, result

        results = await asyncio.gather(*[run_agent(agent) for agent in agents], return_exceptions=True)
        for result in results:
            if isinstance(result, Exception):
                logger.error("agent_failed", extra={"error": str(result)})
                continue
            name, output = result
            outputs[name] = output
        return outputs
