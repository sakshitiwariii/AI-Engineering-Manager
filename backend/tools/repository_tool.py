import os
import asyncio
import logging
import shutil
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

os.environ["GIT_PYTHON_REFRESH"] = "quiet"

try:
    import git
    from git.exc import GitCommandError
except Exception:
    git = None
    GitCommandError = Exception

from core.config import settings
from api.exceptions import AppValidationError
from utils.patterns import normalize_github_url, should_ignore_path

logger = logging.getLogger(__name__)


class RepositoryTool:
    def __init__(self) -> None:
        self.repo_dir = Path(settings.REPO_DIR)
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.repo_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def clone_github(self, github_url: str, branch: str | None = None) -> Path:
        repo_slug, url_branch = normalize_github_url(github_url)
        branch = branch or url_branch
        target = self.repo_dir / repo_slug.replace("/", "_")
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True, exist_ok=True)
        clone_url = f"https://github.com/{repo_slug}.git"

        def _clone() -> None:
            if git is None:
                raise AppValidationError(
                    "Git executable is not available on this server environment. "
                    "Please upload the repository as a ZIP file instead."
                )
            kwargs: dict = {"depth": 1}
            if branch:
                kwargs["branch"] = branch
            git.Repo.clone_from(clone_url, target, **kwargs)

        try:
            await asyncio.to_thread(_clone)
        except GitCommandError as exc:
            logger.error("github_clone_failed", extra={"url": github_url, "error": str(exc)})
            raise AppValidationError(f"Failed to clone repository: {exc}") from exc

        return target

    async def extract_zip(self, zip_path: Path, destination_name: str) -> Path:
        target = self.repo_dir / destination_name
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True, exist_ok=True)

        def _extract() -> None:
            with zipfile.ZipFile(zip_path, "r") as archive:
                for member in archive.infolist():
                    if member.is_dir():
                        continue

                    normalized = PurePosixPath(member.filename)
                    if normalized.is_absolute() or ".." in normalized.parts:
                        raise AppValidationError("ZIP archive contains unsafe paths")

                    target_resolved = target.resolve()
                    destination = (target / normalized).resolve()
                    try:
                        destination.relative_to(target_resolved)
                    except ValueError:
                        raise AppValidationError("ZIP archive contains unsafe paths")

                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member, "r") as source, destination.open("wb") as output:
                        shutil.copyfileobj(source, output)

        await asyncio.to_thread(_extract)

        children = [p for p in target.iterdir() if not p.name.startswith("__MACOSX")]
        if len(children) == 1 and children[0].is_dir():
            return children[0]
        return target

    def list_files(self, root: Path) -> list[Path]:
        files: list[Path] = []
        for path in root.rglob("*"):
            if path.is_file() and not should_ignore_path(path.relative_to(root)):
                files.append(path)
        return files

    def read_file(self, path: Path, max_bytes: int = 500_000) -> str | None:
        if not path.exists() or not path.is_file():
            return None
        if path.stat().st_size > max_bytes:
            return None
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None

    def read_directory_tree(self, root: Path, max_depth: int = 4) -> dict:
        def walk(current: Path, depth: int) -> dict:
            if depth > max_depth:
                return {"name": current.name, "type": "directory", "truncated": True}
            node: dict = {"name": current.name, "type": "directory", "children": []}
            try:
                entries = sorted(current.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
            except PermissionError:
                return node
            for entry in entries:
                if should_ignore_path(entry.relative_to(root)):
                    continue
                if entry.is_dir():
                    node["children"].append(walk(entry, depth + 1))
                else:
                    node["children"].append({"name": entry.name, "type": "file"})
            return node

        return walk(root, 0)

    def get_repo_name_from_url(self, github_url: str) -> str:
        parsed = urlparse(github_url)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2:
            return f"{parts[-2]}_{parts[-1]}"
        return parts[-1] if parts else "repository"
