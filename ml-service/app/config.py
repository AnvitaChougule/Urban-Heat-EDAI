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

    def __init__(self):
        self.DATA_DIR: Path = self._resolve(os.getenv("DATA_DIR", ""), self.BASE_DIR / "data")
        self.OUTPUT_DIR: Path = self._resolve(os.getenv("OUTPUT_DIR", ""), self.BASE_DIR / "outputs")

        default_ds = self.DATA_DIR / "pune_dataset.parquet"
        if not default_ds.exists() and (self.DATA_DIR / "v6" / "dataset" / "pune_dataset.parquet").exists():
            default_ds = self.DATA_DIR / "v6" / "dataset" / "pune_dataset.parquet"   # v6 dataset folder
        self.DATASET_PATH: Path = self._resolve(os.getenv("DATASET_PATH", ""), default_ds)
        default_model = self.DATA_DIR / "cb_res_mean.cbm"
        if not default_model.exists() and (self.BASE_DIR / "cb_res_mean.cbm").exists():
            default_model = self.BASE_DIR / "cb_res_mean.cbm"   # model dropped at the repo root
        self.MODEL_PATH: Path = self._resolve(os.getenv("MODEL_PATH", ""), default_model)
        self.MODEL_SUMMARY_PATH: Path = self._resolve(os.getenv("MODEL_SUMMARY_PATH", ""), self.DATA_DIR / "pune_v6_model_summary.json")
        self.BOUNDARY_PATH: Path = self._resolve(os.getenv("BOUNDARY_PATH", ""), self.DATA_DIR / "pune-admin-wards_2017.geojson")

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
