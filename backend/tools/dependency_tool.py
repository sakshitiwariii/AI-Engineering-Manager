import json
import re
from pathlib import Path

from utils.patterns import should_ignore_path


class DependencyTool:
    MANIFEST_FILES = [
        "requirements.txt",
        "requirements-dev.txt",
        "pyproject.toml",
        "package.json",
        "package-lock.json",
        "Pipfile",
        "setup.py",
        "poetry.lock",
    ]

    def analyze(self, root: Path) -> dict:
        manifests: dict[str, str | dict] = {}
        python_deps: list[str] = []
        node_deps: list[str] = []
        duplicates: list[str] = []

        for manifest_name in self.MANIFEST_FILES:
            for path in root.rglob(manifest_name):
                if should_ignore_path(path.relative_to(root)):
                    continue
                rel = str(path.relative_to(root))
                content = self._read_manifest(path)
                if content is None:
                    continue
                manifests[rel] = content
                if manifest_name == "requirements.txt":
                    python_deps.extend(self._parse_requirements(content))
                elif manifest_name == "pyproject.toml" and isinstance(content, str):
                    python_deps.extend(self._parse_pyproject(content))
                elif manifest_name == "package.json" and isinstance(content, dict):
                    node_deps.extend(content.get("dependencies", {}).keys())
                    node_deps.extend(content.get("devDependencies", {}).keys())

        seen: set[str] = set()
        for dep in python_deps + node_deps:
            normalized = dep.lower().split("[")[0]
            if normalized in seen:
                duplicates.append(normalized)
            seen.add(normalized)

        return {
            "manifests_found": list(manifests.keys()),
            "python_dependencies": sorted(set(python_deps)),
            "node_dependencies": sorted(set(node_deps)),
            "duplicate_dependencies": sorted(set(duplicates)),
            "manifest_count": len(manifests),
        }

    def _read_manifest(self, path: Path) -> str | dict | None:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None
        if path.name.endswith(".json"):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return text
        return text

    def _parse_requirements(self, content: str) -> list[str]:
        deps: list[str] = []
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            match = re.match(r"^([a-zA-Z0-9_\-.]+)", line)
            if match:
                deps.append(match.group(1))
        return deps

    def _parse_pyproject(self, content: str) -> list[str]:
        deps: list[str] = []
        in_deps = False
        for line in content.splitlines():
            if line.strip().startswith("[project.dependencies]") or "dependencies = [" in line:
                in_deps = True
                continue
            if in_deps:
                if line.strip().startswith("]"):
                    in_deps = False
                    continue
                match = re.search(r"['\"]([a-zA-Z0-9_\-.]+)", line)
                if match:
                    deps.append(match.group(1))
        return deps
