from pathlib import Path

from utils.patterns import should_ignore_path


class DockerTool:
    DOCKER_FILES = ["Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yml"]

    def analyze(self, root: Path) -> dict:
        files: dict[str, str] = {}
        has_dockerfile = False
        has_compose = False
        services: list[str] = []
        exposed_ports: list[str] = []
        base_images: list[str] = []

        for docker_file in self.DOCKER_FILES:
            for path in root.rglob(docker_file):
                if should_ignore_path(path.relative_to(root)):
                    continue
                rel = str(path.relative_to(root))
                try:
                    content = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                files[rel] = content
                if path.name.lower().startswith("dockerfile"):
                    has_dockerfile = True
                    base_images.extend(self._extract_from_lines(content, "FROM "))
                    exposed_ports.extend(self._extract_from_lines(content, "EXPOSE "))
                if "compose" in path.name.lower():
                    has_compose = True
                    services.extend(self._extract_compose_services(content))

        return {
            "files": list(files.keys()),
            "has_dockerfile": has_dockerfile,
            "has_compose": has_compose,
            "services": sorted(set(services)),
            "exposed_ports": sorted(set(exposed_ports)),
            "base_images": sorted(set(base_images)),
            "file_contents": {k: v[:3000] for k, v in files.items()},
        }

    def _extract_from_lines(self, content: str, prefix: str) -> list[str]:
        values: list[str] = []
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.upper().startswith(prefix.upper()):
                values.append(stripped[len(prefix):].strip())
        return values

    def _extract_compose_services(self, content: str) -> list[str]:
        services: list[str] = []
        in_services = False
        indent_level = 0
        for line in content.splitlines():
            if line.strip() == "services:":
                in_services = True
                indent_level = len(line) - len(line.lstrip()) + 2
                continue
            if in_services:
                if not line.strip():
                    continue
                current_indent = len(line) - len(line.lstrip())
                if current_indent < indent_level:
                    break
                if current_indent == indent_level and line.strip().endswith(":"):
                    services.append(line.strip()[:-1])
        return services
