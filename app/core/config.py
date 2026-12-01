import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "Frontline Intake"
    app_version: str = "0.1.0"
    api_v1_prefix: str = "/api/v1"
    database_url: str = field(
        default_factory=lambda: os.environ.get("DATABASE_URL", "sqlite:///./frontlineintake.sqlite")
    )
    celery_broker_url: str = "sqla+sqlite:///./celery_broker.sqlite"
    celery_result_backend: str = "db+sqlite:///./celery_results.sqlite"
    openai_api_key: str | None = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY"))
    openai_model: str = "gpt-6-luna"
    openai_decision_model: str = "gpt-6-luna"
    llm_max_workers: int = 5
    # Where the requests to and responses from OpenAI are saved. Set ARTIFACTS_DIR to empty to turn off.
    artifacts_dir: str = field(default_factory=lambda: os.environ.get("ARTIFACTS_DIR", "artifacts"))
    diagnosis_probability_threshold: float = 0.5


settings = Settings()
