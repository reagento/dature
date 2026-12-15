"""Tests for dumpers — the write side of the loaders in ``dature.coercion.base``."""

from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

import pytest

from dature.coercion.dumpers import (
    base64url_bytes_to_string,
    base64url_str_to_string,
    byte_size_to_string,
    bytes_to_string,
    file_content_to_string,
    payment_card_number_to_string,
    secret_str_to_string,
    timedelta_to_string,
    url_to_string,
)
from dature.fields.byte_size import ByteSize
from dature.fields.file_content import FileContent
from dature.fields.payment_card import PaymentCardNumber
from dature.fields.secret_str import SecretStr


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (b"hello", "hello"),
        (b"", ""),
    ],
)
def test_bytes_to_string(value: bytes, expected: str) -> None:
    assert bytes_to_string(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (timedelta(seconds=90), "0:01:30"),
        (timedelta(days=1, hours=2, minutes=30), "1 day, 2:30:00"),
        (timedelta(microseconds=500000), "0:00:00.500000"),
    ],
)
def test_timedelta_to_string(value: timedelta, expected: str) -> None:
    assert timedelta_to_string(value) == expected


def test_url_to_string() -> None:
    assert url_to_string(urlparse("https://example.com/path?q=1")) == "https://example.com/path?q=1"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (b"hi", "aGk="),
        (b"", ""),
    ],
)
def test_base64url_bytes_to_string(value: bytes, expected: str) -> None:
    assert base64url_bytes_to_string(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("hi", "aGk="),
        ("", ""),
    ],
)
def test_base64url_str_to_string(value: str, expected: str) -> None:
    assert base64url_str_to_string(value) == expected


def test_secret_str_to_string() -> None:
    assert secret_str_to_string(SecretStr("s3cret")) == "s3cret"


def test_payment_card_number_to_string() -> None:
    assert payment_card_number_to_string(PaymentCardNumber("4111111111111111")) == "4111111111111111"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (ByteSize("10mb"), "10000000"),
        (ByteSize(1024), "1024"),
    ],
)
def test_byte_size_to_string(value: ByteSize, expected: str) -> None:
    assert byte_size_to_string(value) == expected


def test_file_content_to_string() -> None:
    path = Path("a/b.txt")

    assert file_content_to_string(FileContent(path)) == str(path)
