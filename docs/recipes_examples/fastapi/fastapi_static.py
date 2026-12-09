import os
from dataclasses import dataclass
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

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


app = FastAPI()


@app.get("/hello")
def hello(settings: Settings = Depends(get_settings)) -> dict[str, str | bool]:
    return {"message": settings.greeting, "debug": settings.debug}


os.environ["APP_DEBUG"] = "true"  # a real variable beats the file

with TestClient(app) as client:
    assert client.get("/hello").json() == {"message": "hello", "debug": True}

    app.dependency_overrides[get_settings] = lambda: Settings(greeting="mocked")
    assert client.get("/hello").json() == {"message": "mocked", "debug": True}
