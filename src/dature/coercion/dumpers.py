"""Value → string forms that the loaders in :mod:`dature.coercion.base` read back.

Each function is the inverse of the ``*_from_string`` loader of the same type.
They exist for ``dature generate-defaults``, which must write a default in the
form the loader accepts.
"""

import base64
from datetime import timedelta
from urllib.parse import ParseResult

from dature.fields.byte_size import ByteSize
from dature.fields.file_content import FileContent
from dature.fields.payment_card import PaymentCardNumber
from dature.fields.secret_str import SecretStr


def bytes_to_string(value: bytes) -> str:
    return value.decode("utf-8", errors="surrogateescape")


def timedelta_to_string(value: timedelta) -> str:
    return str(value)


def url_to_string(value: ParseResult) -> str:
    return value.geturl()


def base64url_bytes_to_string(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii")


def base64url_str_to_string(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode("utf-8")).decode("ascii")


def secret_str_to_string(value: SecretStr) -> str:
    return value.get_secret_value()


def payment_card_number_to_string(value: PaymentCardNumber) -> str:
    return value.get_raw_number()


def byte_size_to_string(value: ByteSize) -> str:
    return str(int(value))


def file_content_to_string(value: FileContent[str] | FileContent[bytes]) -> str:
    return str(value.path)
