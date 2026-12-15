import os
from dataclasses import dataclass
from pathlib import Path

from litestar import Litestar, get
from litestar.di import Provide
from litestar.testing import TestClient

import dature


@dature.load(
    dature.EnvFileSource(
        file=Path(__file__).parent / "sources" / "static.env", prefix="APP_"
    ),
    dature.EnvSource(prefix="APP_"),
    cache=True,
)
@dataclass
class Settings:
    greeting: str
    debug: bool = False


def get_settings() -> Settings:
    return Settings()


@get("/hello")
async def hello(settings: Settings) -> dict[str, str | bool]:
    return {"message": settings.greeting, "debug": settings.debug}


app = Litestar(
    route_handlers=[hello],
    dependencies={"settings": Provide(get_settings, sync_to_thread=False)},
)

os.environ["APP_DEBUG"] = "true"  # a real variable beats the file

with TestClient(app) as client:
    assert client.get("/hello").json() == {"message": "hello", "debug": True}

# In tests, provide a different object under the same name.
test_app = Litestar(
    route_handlers=[hello],
    dependencies={
        "settings": Provide(
            lambda: Settings(greeting="mocked"), sync_to_thread=False
        )
    },
)

with TestClient(test_app) as client:
    assert client.get("/hello").json()["message"] == "mocked"
