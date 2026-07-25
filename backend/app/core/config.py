# ════════════════════════════════════════════════════════════════
# Central configuration — reads environment variables once via
# pydantic-settings, applies sane defaults, and exposes derived
# flags (e.g. whether we're running against real external APIs
# or the built-in simulator).
# ════════════════════════════════════════════════════════════════
from pydantic_settings import BaseSettings, SettingsConfigDict


def _is_placeholder(value: str | None, marker: str = "REPLACE") -> bool:
    return not value or value.strip() == "" or marker in value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Server
    environment: str = "development"
    port: int = 4000
    client_origin: str = "*"

    # MongoDB
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "netmile"

    # JWT
    jwt_access_secret: str = "dev_access_secret_change_me"
    jwt_refresh_secret: str = "dev_refresh_secret_change_me"
    jwt_access_expires_minutes: int = 15
    jwt_refresh_expires_days: int = 30
    jwt_algorithm: str = "HS256"

    # AI — Anthropic direct (only needed if NOT using Bedrock)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"
    ai_provider_mode: str = ""

    # AWS Bedrock — credentials come from .env ONLY, never hardcoded here
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"
    bedrock_model_id: str = "us.anthropic.claude-sonnet-4-5-20251101"

    # Data providers
    dat_api_key: str = ""
    dat_api_base_url: str = "https://api.dat.com/v2"
    truckstop_api_key: str = ""
    eia_api_key: str = ""

    # OpenRouteService — real road-network mileage (free tier ~2k req/day)
    # https://openrouteservice.org/dev/#/signup
    ors_api_key: str = ""

    # OpenWeatherMap — route weather risk (free tier)
    # https://home.openweathermap.org/users/sign_up
    owm_api_key: str = ""

    # FMCSA — carrier safety/authority verification (public, no key)
    # https://mobile.fmcsa.dot.gov/developer/
    fmcsa_web_key: str = ""

    # Simulation
    sim_tick_interval_seconds: int = 8

    # Dataset provider — serve real parsed broker loads instead of simulator
    use_dataset_loads: bool = True

    @property
    def ai_mode(self) -> str:
        if self.ai_provider_mode == "live":
            return "live"
        if self.ai_provider_mode == "simulated":
            return "simulated"
        if (not _is_placeholder(self.aws_access_key_id)
                and not _is_placeholder(self.aws_secret_access_key)):
            return "live"
        return "live" if not _is_placeholder(self.anthropic_api_key) else "simulated"

    @property
    def dat_is_live(self) -> bool:
        return not _is_placeholder(self.dat_api_key)

    @property
    def truckstop_is_live(self) -> bool:
        return not _is_placeholder(self.truckstop_api_key)

    @property
    def eia_is_live(self) -> bool:
        return not _is_placeholder(self.eia_api_key)

    @property
    def ors_is_live(self) -> bool:
        return not _is_placeholder(self.ors_api_key)

    @property
    def owm_is_live(self) -> bool:
        return not _is_placeholder(self.owm_api_key)

    @property
    def fmcsa_is_live(self) -> bool:
        return not _is_placeholder(self.fmcsa_web_key)


settings = Settings()
