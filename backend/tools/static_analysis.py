from pathlib import Path

from tools.dependency_tool import DependencyTool
from tools.docker_tool import DockerTool
from tools.filesystem_tool import FilesystemTool
from tools.github_tool import GitHubTool
from tools.python_ast_tool import PythonASTTool
from tools.repository_tool import RepositoryTool
from utils.patterns import (
    SECRET_PATTERNS,
    SQL_INJECTION_PATTERNS,
    UNSAFE_PATTERNS,
    scan_line_for_patterns,
    should_ignore_path,
)


class StaticAnalysisRunner:
    def __init__(self) -> None:
        self.repo_tool = RepositoryTool()
        self.filesystem_tool = FilesystemTool(self.repo_tool)
        self.ast_tool = PythonASTTool()
        self.dependency_tool = DependencyTool()
        self.docker_tool = DockerTool()
        self.github_tool = GitHubTool()

    def run(self, root: Path) -> dict:
        filesystem = self.filesystem_tool.analyze(root)
        ast_analysis = self.ast_tool.analyze_directory(root)
        dependencies = self.dependency_tool.analyze(root)
        docker = self.docker_tool.analyze(root)
        github = self.github_tool.analyze(root)
        security = self._run_security_scan(root)
        directory_tree = self.repo_tool.read_directory_tree(root)

        key_files = self._collect_key_files(root)

        return {
            "filesystem": filesystem,
            "python_ast": ast_analysis,
            "dependencies": dependencies,
            "docker": docker,
            "github": github,
            "security_scan": security,
            "directory_tree": directory_tree,
            "key_files": key_files,
        }

    def _run_security_scan(self, root: Path) -> dict:
        findings: list[dict] = []
        scanned_files = 0

        scan_extensions = {".py", ".js", ".ts", ".tsx", ".jsx", ".env", ".yaml", ".yml", ".json", ".toml"}
        for path in root.rglob("*"):
            if not path.is_file() or should_ignore_path(path.relative_to(root)):
                continue
            if path.suffix.lower() not in scan_extensions and path.name not in {".env", ".env.example"}:
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            scanned_files += 1
            rel = str(path.relative_to(root))
            for line_no, line in enumerate(lines, start=1):
                for patterns, category in [
                    (SECRET_PATTERNS, "secret"),
                    (UNSAFE_PATTERNS, "unsafe_code"),
                    (SQL_INJECTION_PATTERNS, "sql_injection"),
                ]:
                    for finding in scan_line_for_patterns(line, patterns):
                        findings.append({
                            "file": rel,
                            "line": line_no,
                            "category": category,
                            "type": finding["type"],
                            "snippet": finding["line"],
                        })

        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for finding in findings:
            if finding["category"] == "secret":
                severity_counts["critical"] += 1
            elif finding["category"] == "sql_injection":
                severity_counts["high"] += 1
            elif finding["category"] == "unsafe_code":
                severity_counts["medium"] += 1
            else:
                severity_counts["low"] += 1

        return {
            "scanned_files": scanned_files,
            "findings": findings[:100],
            "finding_count": len(findings),
            "severity_counts": severity_counts,
        }

    def _collect_key_files(self, root: Path) -> dict[str, str]:
        candidates = [
            "README.md", "readme.md", "pyproject.toml", "requirements.txt",
            "package.json", "Dockerfile", "docker-compose.yml", "main.py",
            "app.py", "manage.py", "setup.py", ".env.example",
        ]
        key_files: dict[str, str] = {}
        for name in candidates:
            for path in root.rglob(name):
                if should_ignore_path(path.relative_to(root)):
                    continue
                content = self.repo_tool.read_file(path, max_bytes=8000)
                if content:
                    key_files[str(path.relative_to(root))] = content
                break
        return key_files
