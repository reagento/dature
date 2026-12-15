# Python 3.14+ — ``field(doc=...)`` does not exist on older versions.
import sys

if sys.version_info < (3, 14):
    sys.stderr.write("generate_schema_docs.py requires Python 3.14+\n")
    raise SystemExit(77)

# --8<-- [start:example]
from dataclasses import dataclass, field

from dature import EnvFileSource, load


@dataclass
class Settings:
    api_key: str = field(doc="Key for the upstream API")
    port: int = field(default=8080, doc="HTTP port")


def build() -> Settings:
    return load(EnvFileSource(file=".env"), schema=Settings)


# --8<-- [end:example]
