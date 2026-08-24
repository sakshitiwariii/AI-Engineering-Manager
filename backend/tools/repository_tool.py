import io
import os
import asyncio
import logging
import shutil
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

import httpx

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

    async def clone_github(
        self, github_url: str, branch: str | None = None, token: str | None = None
    ) -> Path:
        repo_slug, url_branch = normalize_github_url(github_url)
        branch = branch or url_branch
        target = self.repo_dir / repo_slug.replace("/", "_")
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True, exist_ok=True)

        git_available = shutil.which("git") is not None
        if git_available and git is not None:
            clone_url = f"https://github.com/{repo_slug}.git"

            def _clone() -> None:
                kwargs: dict = {"depth": 1}
                if branch:
                    kwargs["branch"] = branch
                git.Repo.clone_from(clone_url, target, **kwargs)

            try:
                await asyncio.to_thread(_clone)
                return target
            except Exception as exc:
                logger.warning(
                    f"Git CLI clone failed ({exc}), falling back to direct GitHub archive download"
                )

        # Fallback / Serverless Mode: Pure Python GitHub archive download & extract
        await self._download_and_extract_github_zip(repo_slug, branch, target, token)
        return target

    async def _download_and_extract_github_zip(
        self, repo_slug: str, branch: str | None, target_dir: Path, token: str | None = None
    ) -> None:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "AIEngineeringManager/1.0",
        }
        if token and token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"

        urls_to_try = []
        if branch:
            urls_to_try.append(f"https://api.github.com/repos/{repo_slug}/zipball/{branch}")
            urls_to_try.append(f"https://github.com/{repo_slug}/archive/refs/heads/{branch}.zip")
        urls_to_try.append(f"https://api.github.com/repos/{repo_slug}/zipball")
        urls_to_try.append(f"https://github.com/{repo_slug}/archive/HEAD.zip")

        last_error = None
        async with httpx.AsyncClient(follow_redirects=True, timeout=60.0) as client:
            for url in urls_to_try:
                try:
                    resp = await client.get(url, headers=headers)
                    if resp.status_code == 200:
                        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                            root_prefix = None
                            for member in zf.namelist():
                                parts = member.split("/", 1)
                                if len(parts) > 1 and parts[1]:
                                    if root_prefix is None:
                                        root_prefix = parts[0] + "/"
                                    rel_path = member[len(root_prefix) :]
                                    if not rel_path or should_ignore_path(Path(rel_path)):
                                        continue
                                    dest = target_dir / rel_path
                                    if member.endswith("/"):
                                        dest.mkdir(parents=True, exist_ok=True)
                                    else:
                                        dest.parent.mkdir(parents=True, exist_ok=True)
                                        with dest.open("wb") as out_f:
                                            out_f.write(zf.read(member))
                        return
                    else:
                        last_error = f"HTTP {resp.status_code}"
                except Exception as e:
                    last_error = str(e)
                    continue

        raise AppValidationError(
            f"Failed to download repository '{repo_slug}' from GitHub ({last_error}). "
            "If this is a private repository, please check your permissions or personal access token."
        )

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

                    raw_path = PurePosixPath(member.filename)
                    # Skip root folder if archive wraps files
                    if len(raw_path.parts) > 1:
                        rel = Path(*raw_path.parts[1:])
                    else:
                        rel = Path(*raw_path.parts)

                    if should_ignore_path(rel):
                        continue

                    # Prevent Zip Slip directory traversal vulnerability
                    resolved = (target / rel).resolve()
                    if not resolved.is_relative_to(target.resolve()):
                        raise AppValidationError(f"Invalid path in ZIP: {member.filename}")

                    resolved.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member) as src, resolved.open("wb") as dst:
                        shutil.copyfileobj(src, dst)

        await asyncio.to_thread(_extract)
        return target

    def read_directory_tree(self, root: Path, max_depth: int = 4) -> str:
        lines: list[str] = []

        def _walk(current: Path, prefix: str = "", depth: int = 0) -> None:
            if depth > max_depth:
                return
            try:
                entries = sorted(list(current.iterdir()), key=lambda p: (p.is_file(), p.name.lower()))
            except OSError:
                return

            valid_entries = []
            for entry in entries:
                try:
                    rel = entry.relative_to(root)
                    if should_ignore_path(rel):
                        continue
                    valid_entries.append(entry)
                except ValueError:
                    continue

            for i, entry in enumerate(valid_entries[:30]):
                is_last = i == (len(valid_entries) - 1)
                connector = "└── " if is_last else "├── "
                lines.append(f"{prefix}{connector}{entry.name}")
                if entry.is_dir():
                    next_prefix = prefix + ("    " if is_last else "│   ")
                    _walk(entry, next_prefix, depth + 1)

            if len(valid_entries) > 30:
                lines.append(f"{prefix}... ({len(valid_entries) - 30} more items)")

        _walk(root)
        return "\n".join(lines)

    def read_file(self, path: Path, max_bytes: int = 8000) -> str:
        try:
            with open(path, "rb") as f:
                data = f.read(max_bytes)
            return data.decode("utf-8", errors="replace")
        except Exception:
            return ""

