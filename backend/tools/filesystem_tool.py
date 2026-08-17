from collections import Counter
from pathlib import Path

from tools.repository_tool import RepositoryTool
from utils.patterns import should_ignore_path


class FilesystemTool:
    CODE_EXTENSIONS = {
        ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs",
        ".rb", ".php", ".cs", ".cpp", ".c", ".h", ".swift", ".kt",
        ".scala", ".sql", ".yaml", ".yml", ".json", ".toml", ".md",
    }

    def __init__(self, repo_tool: RepositoryTool | None = None) -> None:
        self.repo_tool = repo_tool or RepositoryTool()

    def analyze(self, root: Path) -> dict:
        total_files = 0
        total_lines = 0
        code_files = 0
        code_lines = 0
        extensions: Counter[str] = Counter()
        languages: Counter[str] = Counter()

        for path in root.rglob("*"):
            if not path.is_file() or should_ignore_path(path.relative_to(root)):
                continue
            total_files += 1
            ext = path.suffix.lower()
            extensions[ext or "no_ext"] += 1
            lang = self._extension_to_language(ext)
            if lang:
                languages[lang] += 1

            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            line_count = content.count("\n") + (1 if content else 0)
            total_lines += line_count
            if ext in self.CODE_EXTENSIONS:
                code_files += 1
                code_lines += line_count

        return {
            "total_files": total_files,
            "total_lines": total_lines,
            "code_files": code_files,
            "code_lines": code_lines,
            "extensions": dict(extensions.most_common(20)),
            "languages": dict(languages.most_common()),
        }

    def _extension_to_language(self, ext: str) -> str | None:
        mapping = {
            ".py": "Python",
            ".js": "JavaScript",
            ".ts": "TypeScript",
            ".tsx": "TypeScript",
            ".jsx": "JavaScript",
            ".java": "Java",
            ".go": "Go",
            ".rs": "Rust",
            ".rb": "Ruby",
            ".php": "PHP",
            ".cs": "C#",
            ".cpp": "C++",
            ".c": "C",
            ".swift": "Swift",
            ".kt": "Kotlin",
            ".scala": "Scala",
            ".sql": "SQL",
        }
        return mapping.get(ext)
