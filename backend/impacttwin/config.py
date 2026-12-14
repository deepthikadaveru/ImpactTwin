from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    database_url: str = "sqlite:///./data/impacttwin.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    data_dir: str = "./data"
    lab_wsl_distro: str = ""
    gnnet_development_evidence: str = "docs/experiments/gnnet-campaign/disjoint-calibration.json"
    gnnet_research_model_dir: str = ""
    gnnet_comparison_run_dir: str = ""
    gnnet_warehouse_dir: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    @property
    def origins(self): return [v.strip() for v in self.cors_origins.split(",") if v.strip()]
settings = Settings()
