# Secrets and masking: rules and pitfalls

Full reference: https://dature.readthedocs.io/en/latest/basic/masking/ and https://dature.readthedocs.io/en/latest/advanced/special-types/.

- **Never put secrets in a committed file.** Read them from environment variables, a git-ignored `.env` (`EnvFileSource`), Docker/Kubernetes secrets (`DockerSecretsSource(dir_="/run/secrets")`) or a secret store source. Put the secret source after the file defaults so it overrides them.
- **Type secret fields `SecretStr`** (`from dature.fields import SecretStr`): `str()` and `repr()` hide the value, `get_secret_value()` returns it. `SecretStr` and `PaymentCardNumber` fields are always masked in errors and logs.
- **Masking is on by default and total.** `masking_mode="all"` replaces every value in errors, debug logs, `LoadReport` and source `repr()` with `<REDACTED>`. `"secrets_only"` masks secrets only (by type, by name, by heuristic with `dature[secure]`); `"none"` masks nothing. Set it per call, in `Dature(masking={...})` or with `DATURE_MASKING__MASKING_MODE`.
- **Name patterns** (substring, case-insensitive): `password`, `passwd`, `secret`, `token`, `key`, `auth`, `credential`, `uri`, `url`. Extend with `load(..., secret_field_names=("dsn",))`. That covers schema fields only; to also mask raw keys of a `dict[str, str]` field use `Dature(masking={"secret_field_names": (...)})`.
- **Never leave `masking_mode="none"` in committed code** or in shared logs; it is for a developer machine with fake data.
- **A `field_mapping` alias of a secret field is masked too**, even if the alias looks harmless.
- **`FileContent`** fields hold a path in the config and expose the file content as `.data` (text, or bytes with `FileContent[bytes]`) and the path as `.path`. Relative paths resolve from the working directory, not from the config file. Typical use: `/run/secrets/db_password`.
- **Other special types:** `ByteSize` (`"10 MiB"` to bytes), `URL`, `Base64UrlStr`/`Base64UrlBytes`.

```python
import os
from dataclasses import dataclass

import dature
from dature.fields import SecretStr

os.environ["SEC_DB_PASSWORD"] = "my-database-password"


@dataclass
class Config:
    db_password: SecretStr


config = dature.load(dature.EnvSource(prefix="SEC_"), schema=Config)

assert repr(config.db_password) == "SecretStr('**********')"
assert config.db_password.get_secret_value() == "my-database-password"
```
