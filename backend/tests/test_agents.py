import pytest

from agents.implementations import SecurityAgent
from agents.llm_client import LLMClient


class OfflineLLMClient(LLMClient):
    def __init__(self) -> None:
        self.client = None
        self.model = "offline"


@pytest.mark.asyncio
async def test_security_agent_merges_deterministic_findings():
    static_analysis = {
        "security_scan": {
            "findings": [
                {
                    "file": "config.py",
                    "line": 1,
                    "category": "secret",
                    "type": "hardcoded_api_key",
                    "snippet": 'API_KEY = "sk-123456789012345678901234567890"',
                },
                {
                    "file": "db.py",
                    "line": 10,
                    "category": "sql_injection",
                    "type": "fstring_sql",
                    "snippet": 'cursor.execute(f"SELECT * FROM users WHERE id={user_id}")',
                },
            ],
            "finding_count": 2,
        }
    }

    agent = SecurityAgent(llm_client=OfflineLLMClient())
    result = await agent.run(static_analysis)
    data = result["data"]

    assert len(data["issues"]) >= 2
    assert data["severity"] in {"critical", "high", "medium", "low"}
    titles = {issue["title"] for issue in data["issues"]}
    assert "Hardcoded Api Key" in titles or any("api" in t.lower() for t in titles)
