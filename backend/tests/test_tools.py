from pathlib import Path
import pytest

from tools.filesystem_tool import FilesystemTool
from tools.python_ast_tool import PythonASTTool
from tools.static_analysis import StaticAnalysisRunner


@pytest.fixture
def sample_repo(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    src.mkdir()
    (src / "app.py").write_text(
        "import os\n\n"
        "class Service:\n"
        "    def run(self):\n"
        "        if True:\n"
        "            return 1\n\n"
        "def helper():\n"
        "    return 2\n",
        encoding="utf-8",
    )
    (tmp_path / "requirements.txt").write_text("fastapi>=0.100\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Sample\n", encoding="utf-8")
    return tmp_path


def test_filesystem_tool(sample_repo: Path):
    result = FilesystemTool().analyze(sample_repo)
    assert result["total_files"] >= 3
    assert result["code_files"] >= 1


def test_python_ast_tool(sample_repo: Path):
    result = PythonASTTool().analyze_directory(sample_repo)
    assert result["total_classes"] == 1
    assert result["total_functions"] >= 2


def test_static_analysis_runner(sample_repo: Path):
    result = StaticAnalysisRunner().run(sample_repo)
    assert "filesystem" in result
    assert "security_scan" in result
    assert "dependencies" in result


def test_static_analysis_scans_dotenv_for_secrets(sample_repo: Path):
    (sample_repo / ".env").write_text(
        'OPENAI_API_KEY="sk-123456789012345678901234567890"\n',
        encoding="utf-8",
    )
    result = StaticAnalysisRunner().run(sample_repo)
    findings = result["security_scan"]["findings"]
    assert any(".env" in f["file"] for f in findings)
