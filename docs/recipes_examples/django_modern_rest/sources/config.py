from dataclasses import asdict, dataclass, field

from django.conf import settings
from dmr.settings import clear_settings_cache

import dature
from dature import FixedIntervalTrigger
from dature.fields.secret_str import SecretStr


@dataclass
class DatabaseConfig:
    host: str = "localhost"
    port: int = 5432
    user: str = "postgres"
    password: SecretStr = SecretStr("")
    name: str = "postgres"

    @property
    def options(self) -> dict[str, str | int]:
        return {
            "ENGINE": "django.db.backends.postgresql",
            "HOST": self.host,
            "PORT": self.port,
            "USER": self.user,
            "PASSWORD": self.password.get_secret_value(),
            "NAME": self.name,
        }


@dataclass
class DmrSettings:
    validate_responses: bool = False


def apply_live(updated: "AppConfig") -> None:
    """Re-apply the settings Django reads per request, after a reload."""
    settings.DMR_SETTINGS = asdict(updated.dmr)
    settings.SESSION_COOKIE_SECURE = updated.secure_cookies
    settings.CSRF_COOKIE_SECURE = updated.secure_cookies
    clear_settings_cache()


@dature.load(
    dature.EnvSource(prefix="DJANGO_"),
    dature.AwsSecretsManagerSource(
        name="django/flags", region_name="us-east-1"
    ),
    cache=True,
    reload=FixedIntervalTrigger(interval=0.1),
    on_reload=apply_live,
)
@dataclass
class AppConfig:
    secret_key: SecretStr
    database: DatabaseConfig
    allowed_hosts: list[str] = field(default_factory=lambda: ["*"])
    debug: bool = False
    service_name: str = "api"
    use_tz: bool = True

    @property
    def dmr(self) -> DmrSettings:
        # Validating every response costs a pass over the payload — dev only.
        return DmrSettings(validate_responses=self.debug)

    @property
    def secure_cookies(self) -> bool:
        # Browsers drop Secure cookies over plain HTTP, so this follows DEBUG.
        return not self.debug
