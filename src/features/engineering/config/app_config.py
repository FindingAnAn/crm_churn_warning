from dataclasses import dataclass

from settings.database import PostgresConfig

from .env_loader import (
    parse_bool,
    parse_int,
    parse_optional_int,
    require_env,
)


@dataclass
class FeatureGenerationConfig:
    """Feature generation pipeline configuration."""

    # Window aggregation settings
    window_sizes_min: int
    window_sizes_max: int | None  # None = auto-calculate based on data
    recompute_last_n_windows: int  # How many latest windows to always recompute

    # Static feature settings
    static_data_start_date: str
    build_lifetime_asof: bool
    feature_engine: str

    # Data retention

    # Performance tuning
    batch_insert_size: int  # Tables per transaction
    parallel_render: bool
    window_max_workers: int

    @classmethod
    def from_env(cls) -> "FeatureGenerationConfig":
        """Load feature generation config from environment."""
        return cls(
            window_sizes_min=parse_int("WINDOW_SIZES_MIN"),
            window_sizes_max=parse_optional_int("WINDOW_SIZES_MAX"),
            recompute_last_n_windows=parse_int("RECOMPUTE_LAST_N"),
            static_data_start_date=require_env("STATIC_DATA_START"),
            build_lifetime_asof=parse_bool("BUILD_LIFETIME_ASOF"),
            feature_engine=require_env("FEATURE_ENGINE"),
            batch_insert_size=parse_int("BATCH_INSERT_SIZE"),
            parallel_render=parse_bool("PARALLEL_RENDER"),
            window_max_workers=parse_int("WINDOW_MAX_WORKERS"),
        )


@dataclass
class AppConfig:
    """Root application configuration.

    Composes all subsystem configurations into a single config object.
    """

    database: PostgresConfig
    features: FeatureGenerationConfig

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Load complete application config from environment."""
        return cls(
            database=PostgresConfig.from_env(),
            features=FeatureGenerationConfig.from_env(),
        )

    def validate(self) -> None:
        """Validate configuration values.

        Raises:
            ValueError: If configuration is invalid
        """
        if not self.database.host:
            raise ValueError("Database host not configured")
        if not self.database.dbname:
            raise ValueError("Database name not configured")
        if self.features.window_sizes_min < 1:
            raise ValueError("window_sizes_min must be >= 1")
        if self.features.window_max_workers < 1:
            raise ValueError("window_max_workers must be >= 1")
        if self.features.feature_engine not in {"postgres", "pyspark"}:
            raise ValueError("feature_engine must be 'postgres' or 'pyspark'")


def get_config() -> AppConfig:
    """Validate the runtime environment before running feature jobs."""
    config = AppConfig.from_env()
    config.database.validate()
    config.validate()
    return config
