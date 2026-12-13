# Validation: rules and pitfalls

Predicates, examples and the error format are in the docs: https://dature.readthedocs.io/en/latest/basic/validation/ and https://dature.readthedocs.io/en/latest/advanced/strict-mode/.

- **Type coercion is automatic** (`"8080"` to `int`, `"true"` to `bool`, ISO strings to `date`/`datetime`, `Enum`, `Path`, `Decimal`, `UUID`, nested dataclasses, `Optional`/`Union`). Do not write manual `int(...)` conversions.
- **Constraints go in `Annotated`:** `Annotated[int, (V >= 1) & (V <= 65535)]`, `Annotated[str, V.len() >= 3]`. Import `V` from `dature`. Combine with `&`, `|`, `~`.
- **Chained comparisons do not work.** `3 <= V.len() <= 10` is collapsed by Python before dature sees it. Write `(V.len() >= 3) & (V.len() <= 10)`.
- **Rules across several fields** are root validators: `root_validators=(V.root(func, error_message="..."),)` on `load()`, `Loader` or `Dature`. `func(config) -> bool` runs once on the merged object.
- **Per-source rules:** `Source(validators={F[Config].port: V >= 1024})` complements `Annotated` rules for one source.
- **Validators run per source, on the fields that source provides**, then defaults are checked once on the final object. A source that does not provide a field is never blamed for it being missing.
- **`__post_init__` and `@property` keep working**; an exception from `__post_init__` is reported like any load error.
- **Unknown keys are ignored by default**, so a typo in a config file silently does nothing. Enable `strict="warn"` (logs to the `dature` logger) or `strict="error"` (`StrictModeError`) on `load()`, on one `Source`, or via `Dature(loading={"strict": ...})` / `DATURE_LOADING__STRICT`. Recommend `"error"` for new projects.
- **All errors are reported together** as `DatureConfigError` (an exception group of `FieldLoadError`s, each with field path, caret under the value, and source line). Catch `dature.errors.DatureConfigError` when you need to handle it; do not catch bare `Exception` around `load()`.
- **Custom validator:** a frozen dataclass with `get_validator_func()` and `get_error_message()`, usable inside `Annotated` next to built-ins (example in the docs page above).

```python
import os
from dataclasses import dataclass
from typing import Annotated

import dature
from dature import V

os.environ["VAL_PORT"] = "8080"
os.environ["VAL_NAME"] = "billing"


@dataclass
class ServiceConfig:
    port: Annotated[int, (V >= 1) & (V <= 65535)]
    name: Annotated[str, V.len() >= 3]
    workers: Annotated[int, V >= 1] = 4


config = dature.load(dature.EnvSource(prefix="VAL_"), schema=ServiceConfig)

assert config.port == 8080
assert config.workers == 4
```
