import os
from pathlib import Path
from dotenv import load_dotenv, dotenv_values

# Load .env if present
load_dotenv()

# API keys may also live in the repo-root .env. Take only key / model settings from it (never its data paths),
# and only when they are not already set by ml-service/.env or the environment.
_ROOT_ENV = Path(__file__).resolve().parent.parent.parent / ".env"
if _ROOT_ENV.is_file():
    for _k, _v in dotenv_values(_ROOT_ENV).items():
        if _v and (_k.endswith("_API_KEY") or _k in ("GROQ_MODEL", "OPENROUTER_MODEL")) and not os.environ.get(_k):
            os.environ[_k] = _v

class Settings:
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent

    @classmethod
    def _resolve(cls, val: str, default: Path) -> Path:
        if not val:
            return default
        p = Path(val)
        if not p.is_absolute():
            parts = [part for part in p.parts if part not in ("..", ".")]
            return cls.BASE_DIR.joinpath(*parts)
        return p

    def _pick(self, env_key: str, candidates: list) -> Path:
        """The configured path if it exists, else the first candidate that exists, else the configured/first one.

        An old .env (or shell variable) can still point at a pre-reorganisation location such as data/pune_dataset.parquet;
        falling back to the data/v6 layout keeps the legacy endpoints working instead of failing with "file not found"."""
        configured = self._resolve(os.getenv(env_key, ""), candidates[0])
        if configured.exists():
            return configured
        for c in candidates:
            if c.exists():
                return c
        return configured

    def __init__(self):
        data = self.BASE_DIR / "data"
        self.DATA_DIR: Path = self._pick("DATA_DIR", [data])
        self.OUTPUT_DIR: Path = self._resolve(os.getenv("OUTPUT_DIR", ""), self.BASE_DIR / "outputs")

        dirs = list(dict.fromkeys([self.DATA_DIR, data]))
        def cands(*rel):
            return [d.joinpath(*r) for d in dirs for r in rel]

        self.DATASET_PATH: Path = self._pick("DATASET_PATH", cands(
            ("pune_dataset.parquet",), ("v6", "dataset", "pune_dataset.parquet")))
        self.MODEL_PATH: Path = self._pick("MODEL_PATH", cands(("cb_res_mean.cbm",)) + [self.BASE_DIR / "cb_res_mean.cbm"])
        self.MODEL_SUMMARY_PATH: Path = self._pick("MODEL_SUMMARY_PATH", cands(
            ("pune_v6_model_summary.json",), ("v6", "model", "pune_v6_model_summary.json")))
        self.BOUNDARY_PATH: Path = self._pick("BOUNDARY_PATH", cands(
            ("pune-admin-wards_2017.geojson",), ("v6", "extras", "pune-admin-wards_2017.geojson"),
            ("v6", "dataset", "pune-admin-wards_2017.geojson")))

        self.REPORTS_DIR: Path = self.OUTPUT_DIR / "reports"
        self.POINTS_DIR: Path = self.OUTPUT_DIR / "point_level"

    ANCHOR_YEAR: int = int(os.getenv("ANCHOR_YEAR", "2024"))
    FORECAST_YEAR: int = int(os.getenv("FORECAST_YEAR", "2025"))
    SHAP_BATCH_SIZE: int = int(os.getenv("SHAP_BATCH_SIZE", "5000"))
    PRED_BATCH_SIZE: int = int(os.getenv("PRED_BATCH_SIZE", "30000"))

    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "").strip()
    SERPER_API_KEY: str = os.getenv("SERPER_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
    # Comma-separated fallback chain. Defaults are free models (no OpenRouter credit needed); put a paid model first
    # (e.g. "openai/gpt-4o-mini,...") if your account has credit.
    OPENROUTER_MODEL: str = os.getenv(
        "OPENROUTER_MODEL",
        "nvidia/nemotron-3-ultra-550b-a55b:free,baidu/ernie-5.5-flash-preview:free").strip()

settings = Settings()

# Ensure output directories exist
for p in [settings.OUTPUT_DIR, settings.REPORTS_DIR, settings.POINTS_DIR]:
    p.mkdir(parents=True, exist_ok=True)
