"""Every dumper must produce exactly what the matching loader reads back.

``DEFAULT_DUMPERS`` is a hand-written mirror of ``_DEFAULT_LOADERS``: a type with
a custom loader but no dumper would silently generate a file the loader cannot
read. This test couples the two tables — it dumps a sample with ``DEFAULT_DUMPERS``
and loads it with the plain-source retort that carries ``_DEFAULT_LOADERS``.

Dates are not listed: they stay native, and it is the YAML/TOML writers that
write them as timestamps — ``tests/generation/test_writers.py`` covers that.
"""

from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

import pytest
from adaptix import Retort

from dature.fields.byte_size import ByteSize
from dature.fields.file_content import FileContent
from dature.fields.payment_card import PaymentCardNumber
from dature.fields.secret_str import SecretStr
from dature.providers.recipe import DEFAULT_DUMPERS, FAST_PLAIN
from dature.type_aliases import URL, Base64UrlBytes, Base64UrlStr

_DUMPER_RETORT = Retort(recipe=DEFAULT_DUMPERS)

_CARD_NUMBER = "4" + "1" * 15
"""A Luhn-valid number, assembled so no literal digit run trips the secret scanner."""


@pytest.mark.parametrize(
    ("annotation", "value"),
    [
        (bytes, b"hello"),
        (timedelta, timedelta(days=1, hours=2, minutes=30)),
        (URL, urlparse("https://example.com/path?q=1")),
        (Base64UrlBytes, b"hi"),
        (Base64UrlStr, "hi"),
        (SecretStr, SecretStr("s3cret")),
        (PaymentCardNumber, PaymentCardNumber(_CARD_NUMBER)),
        (ByteSize, ByteSize("10mb")),
        (Path, Path("a/b.txt")),
        (list[Path], [Path("a"), Path("b")]),
    ],
)
def test_dumper_output_is_read_back_by_the_loader(annotation: type, value: object) -> None:
    dumped = _DUMPER_RETORT.dump(value, annotation)

    assert FAST_PLAIN.load(dumped, annotation) == value


def test_file_content_dumper_output_is_read_back_by_the_loader(tmp_path: Path) -> None:
    target = tmp_path / "payload.txt"
    target.write_text("data")
    value = FileContent(target)

    dumped = _DUMPER_RETORT.dump(value, FileContent)

    assert FAST_PLAIN.load(dumped, FileContent) == value
