from django.conf import settings
from dmr import Controller
from dmr.plugins.pydantic import PydanticSerializer


class HealthController(Controller[PydanticSerializer]):
    def get(self) -> dict[str, str | bool]:
        return {"service": settings.SERVICE_NAME, "debug": settings.DEBUG}
