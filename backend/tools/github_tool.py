from pathlib import Path

import yaml

from utils.patterns import should_ignore_path


class GitHubTool:
    WORKFLOW_DIR = ".github/workflows"

    def analyze(self, root: Path) -> dict:
        workflows: dict[str, dict] = {}
        workflow_dir = root / self.WORKFLOW_DIR
        if workflow_dir.exists():
            for path in workflow_dir.glob("*.yml"):
                self._parse_workflow(path, workflows, root)
            for path in workflow_dir.glob("*.yaml"):
                self._parse_workflow(path, workflows, root)

        for path in root.rglob("*.yml"):
            if should_ignore_path(path.relative_to(root)):
                continue
            if "github/workflows" in str(path).replace("\\", "/"):
                continue
            if path.name in {"docker-compose.yml", "docker-compose.yaml"}:
                continue

        ci_files = [p for p in root.rglob("*") if p.name in {".travis.yml", "Jenkinsfile", "azure-pipelines.yml"}]

        return {
            "workflows": workflows,
            "workflow_count": len(workflows),
            "has_ci": len(workflows) > 0 or len(ci_files) > 0,
            "ci_files": [str(p.relative_to(root)) for p in ci_files],
            "workflow_names": list(workflows.keys()),
        }

    def _parse_workflow(self, path: Path, workflows: dict, root: Path) -> None:
        rel = str(path.relative_to(root))
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            data = yaml.safe_load(content) or {}
        except (OSError, yaml.YAMLError):
            workflows[rel] = {"error": "Unable to parse workflow"}
            return

        jobs = data.get("jobs", {})
        triggers = list(data.get("on", data.get(True, [])).keys()) if isinstance(data.get("on", data.get(True, {})), dict) else data.get("on", [])
        workflows[rel] = {
            "name": data.get("name", path.stem),
            "jobs": list(jobs.keys()) if isinstance(jobs, dict) else [],
            "triggers": triggers if isinstance(triggers, list) else [str(triggers)],
            "content_preview": content[:2000],
        }
