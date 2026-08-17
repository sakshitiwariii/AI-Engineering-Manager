import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select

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
from core.database import async_session_factory
from models.entities import AgentOutput, AnalysisResult, AnalysisStatus
from tools.static_analysis import StaticAnalysisRunner

logger = logging.getLogger(__name__)


# Database Async Helpers
async def get_analysis_by_id(analysis_id: UUID) -> AnalysisResult | None:
    async with async_session_factory() as db:
        result = await db.execute(select(AnalysisResult).where(AnalysisResult.id == analysis_id))
        return result.scalar_one_or_none()


async def update_analysis_status(
    analysis_id: UUID,
    status: str,
    progress: int,
    step: str,
    error_message: str | None = None,
    static_analysis: dict | None = None,
    completed: bool = False,
) -> None:
    async with async_session_factory() as db:
        result = await db.execute(select(AnalysisResult).where(AnalysisResult.id == analysis_id))
        analysis = result.scalar_one_or_none()
        if not analysis:
            return
        analysis.status = status
        analysis.progress = progress
        analysis.current_step = step
        if error_message is not None:
            analysis.error_message = error_message
        if static_analysis is not None:
            analysis.static_analysis = static_analysis
        if status == AnalysisStatus.SCANNING and not analysis.started_at:
            analysis.started_at = datetime.now(timezone.utc)
        if completed:
            analysis.completed_at = datetime.now(timezone.utc)
        await db.commit()


async def save_agent_output(
    analysis_id: UUID, agent_name: str, output_data: dict, execution_time_ms: int
) -> None:
    async with async_session_factory() as db:
        output = AgentOutput(
            analysis_result_id=analysis_id,
            agent_name=agent_name,
            output_data=output_data,
            execution_time_ms=execution_time_ms,
        )
        db.add(output)
        try:
            await db.commit()
        except Exception as e:
            logger.warning(f"save_agent_output failed: {e}")
            await db.rollback()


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

    async def run_analysis(self, analysis_id: UUID, repo_path: Path) -> dict[str, Any]:
        """Runs the entire analysis flow in async context."""
        analysis = await get_analysis_by_id(analysis_id)
        if not analysis:
            raise NotFoundError("Analysis", analysis_id)

        try:
            # Step 1: Static scan (filesystem, AST, security patterns)
            await update_analysis_status(
                analysis_id, AnalysisStatus.SCANNING, 12, "Scanning repository files"
            )
            static_analysis = await asyncio.to_thread(self.static_runner.run, repo_path)
            await update_analysis_status(
                analysis_id,
                AnalysisStatus.STATIC_ANALYSIS,
                22,
                "Static analysis complete",
                static_analysis=static_analysis,
            )

            # Step 2: Project overview agent
            await update_analysis_status(
                analysis_id, AnalysisStatus.RUNNING_AGENTS, 28, "Identifying project type"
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
                analysis_id, AnalysisStatus.RUNNING_AGENTS, 35, "Running AI analysis agents"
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
                analysis_id, AnalysisStatus.AGGREGATING, 88, "Generating final report"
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
                AnalysisStatus.COMPLETED,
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
                    AnalysisStatus.FAILED,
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
                            AnalysisStatus.RUNNING_AGENTS,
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
