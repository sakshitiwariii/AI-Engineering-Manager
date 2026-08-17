import re
from pathlib import Path

IGNORED_DIRS = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".next",
    "coverage",
    ".idea",
    ".vscode",
    "env",
}

ALLOWED_DOTFILE_NAMES = {".env", ".env.example", ".travis.yml"}
ALLOWED_DOTFILE_PREFIXES = (".github/",)

IGNORED_EXTENSIONS = {
    ".pyc",
    ".pyo",
    ".so",
    ".dll",
    ".exe",
    ".bin",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".svg",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".mp4",
    ".zip",
    ".tar",
    ".gz",
    ".pdf",
    ".lock",
}

SECRET_PATTERNS = [
    (r"(?i)(api[_-]?key|apikey)\s*[:=]\s*['\"][^'\"]{8,}['\"]", "hardcoded_api_key"),
    (r"(?i)(secret[_-]?key|secretkey)\s*[:=]\s*['\"][^'\"]{8,}['\"]", "hardcoded_secret"),
    (r"(?i)(password|passwd|pwd)\s*[:=]\s*['\"][^'\"]{4,}['\"]", "hardcoded_password"),
    (r"(?i)(aws[_-]?access[_-]?key[_-]?id)\s*[:=]\s*['\"][A-Z0-9]{16,}['\"]", "aws_access_key"),
    (r"(?i)(private[_-]?key)\s*[:=]\s*['\"]-----BEGIN", "private_key"),
    (r"sk-[a-zA-Z0-9]{20,}", "openai_api_key"),
    (r"ghp_[a-zA-Z0-9]{20,}", "github_token"),
    (r"AKIA[0-9A-Z]{16}", "aws_access_key_id"),
]

UNSAFE_PATTERNS = [
    (r"\beval\s*\(", "unsafe_eval"),
    (r"\bexec\s*\(", "unsafe_exec"),
    (r"subprocess\.(call|Popen|run)\s*\(", "subprocess_usage"),
    (r"os\.system\s*\(", "os_system"),
    (r"pickle\.loads\s*\(", "unsafe_pickle"),
    (r"shell\s*=\s*True", "shell_true"),
]

SQL_INJECTION_PATTERNS = [
    (r'execute\s*\(\s*f["\']', "fstring_sql"),
    (r'execute\s*\(\s*["\'].*%s.*["\']\s*%', "format_sql"),
    (r"\.format\s*\(", "string_format_sql"),
]


def should_ignore_path(path: Path) -> bool:
    normalized = path.as_posix()
    if path.name in ALLOWED_DOTFILE_NAMES:
        return False
    if any(normalized.startswith(prefix) for prefix in ALLOWED_DOTFILE_PREFIXES):
        return False

    parts = set(path.parts)
    if parts & IGNORED_DIRS:
        return True
    if path.suffix.lower() in IGNORED_EXTENSIONS:
        return True
    if path.name.startswith("."):
        return True
    return False


def scan_line_for_patterns(line: str, patterns: list[tuple[str, str]]) -> list[dict]:
    findings: list[dict] = []
    for pattern, issue_type in patterns:
        if re.search(pattern, line):
            findings.append({"type": issue_type, "line": line.strip()[:200]})
    return findings


def normalize_github_url(url: str) -> tuple[str, str | None]:
    url = url.rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    branch = None
    if "/tree/" in url:
        base, branch = url.split("/tree/", 1)
        url = base
        branch = branch.split("/")[0]
    parts = url.replace("https://github.com/", "").replace("http://github.com/", "")
    return parts, branch
