from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class SRSASettings:
    dataset_root: Path
    default_db_id: str
    llm_mode: str
    openai_base_url: str
    openai_api_key: str
    openai_model: str
    request_timeout_seconds: int

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key and self.openai_model and self.openai_base_url)


def _load_env_file(repo_root: Path) -> None:
    for candidate in (repo_root / ".env", repo_root / ".env.local"):
        if not candidate.exists():
            continue
        for raw_line in candidate.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if not key:
                continue
            if value and value[0] == value[-1] and value[0] in {'"', "'"}:
                value = value[1:-1]
            os.environ.setdefault(key, value)


def load_settings() -> SRSASettings:
    repo_root = Path(__file__).resolve().parents[2]
    _load_env_file(repo_root)
    dataset_root = Path(os.getenv("SRSA_DATASET_ROOT", repo_root / "data" / "CSpider")).resolve()
    openai_base_url = os.getenv("SRSA_OPENAI_BASE_URL") or os.getenv(
        "DASHSCOPE_BASE_URL",
        "https://api.openai.com/v1",
    )
    openai_api_key = os.getenv("SRSA_OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY", "")
    openai_model = os.getenv("SRSA_OPENAI_MODEL") or os.getenv("DASHSCOPE_MODEL", "")
    return SRSASettings(
        dataset_root=dataset_root,
        default_db_id=os.getenv("SRSA_DEFAULT_DB_ID", "concert_singer"),
        llm_mode=os.getenv("SRSA_LLM_MODE", "auto"),
        openai_base_url=openai_base_url,
        openai_api_key=openai_api_key,
        openai_model=openai_model,
        request_timeout_seconds=int(os.getenv("SRSA_REQUEST_TIMEOUT_SECONDS", "60")),
    )
