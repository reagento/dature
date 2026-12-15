# Extending dature: rules and pitfalls

Full reference: https://dature.readthedocs.io/en/latest/advanced/custom_sources/ , https://dature.readthedocs.io/en/latest/advanced/custom_types/ , https://dature.readthedocs.io/en/latest/advanced/remote/custom/ .

- **Subclass, do not reimplement.** Bases live in `dature.sources.base`: `Source` (implement `_load() -> JSONValue`), `FileSource` (`_load_file(path)`), `FlatKeySource` (flat `dict[str, str]`), `RemoteSource` (`remote_address()` and `_fetch()`). You keep prefix filtering, env expansion, coercion, validation and merging.
- **Source classes are dataclasses:** `@dataclass(kw_only=True, repr=False)`, with `format_name` and `location_label` as class attributes. If you override `__post_init__`, call `super().__post_init__()` first or `when=` validation and `repr()` break.
- **Return JSON-like data** (nested dicts/lists/scalars; type `dature.type_aliases.JSONValue`).
- **Import the third-party parser inside `_load_file` / `_fetch`**, not at module level, so that importing your module never fails when the package is absent.
- **Errors point at lines only if you ask for it.** Override `_build_line_index(content)` to return `{("db", "port"): LineRange, ...}` (or `None`); without it errors still name the field and the file, just not the line. `format_loaders()` adds string-to-type parsers for formats that store everything as text. The full table of overrides (`file_display`, `file_path_for_errors`, `resolve_location`, `location_label`, `_resource_key`) is on the custom sources docs page above.
- **Test the source like a built-in one:** load a small fixture into a dataclass with `dature.load(...)` and assert the result, then a broken fixture and assert the error names the field.
- **Custom type:** `type_loaders={Type: callable}` on a source, on `load()` or on `Dature(...)`. Priority: `Dature` < `load()` < source. The callable receives the raw value (usually a string).
- **Custom validator:** frozen dataclass with `get_validator_func()` and `get_error_message()`.
- **A structural alternative** exists (any dataclass implementing `dature.sources.protocol.SourceProtocol`), but is verbose; prefer subclassing.

```python
import os
from dataclasses import dataclass
from typing import Any, cast

import dature
from dature.sources.base import Source
from dature.type_aliases import JSONValue


@dataclass(kw_only=True, repr=False)
class DictSource(Source):
    format_name: str = "dict"
    location_label: str = "DICT"
    data: dict[str, Any]

    def _load(self) -> JSONValue:
        return cast("JSONValue", self.data)


@dataclass(frozen=True, slots=True)
class Rgb:
    r: int
    g: int
    b: int


def rgb_from_string(value: str) -> Rgb:
    r, g, b = (int(part) for part in value.split(","))
    return Rgb(r, g, b)


@dataclass
class Config:
    host: str
    color: Rgb


os.environ["EXT_COLOR"] = "255,128,0"

config = dature.load(
    DictSource(data={"host": "localhost"}),
    dature.EnvSource(prefix="EXT_", type_loaders={Rgb: rgb_from_string}),
    schema=Config,
)

assert config == Config(host="localhost", color=Rgb(255, 128, 0))
```
