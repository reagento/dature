"""Adaptix provider that marks loader exceptions with the value their message quotes."""

from collections.abc import Callable, Sequence

from adaptix import Loader, Mediator, Provider
from adaptix.load_error import LoadError

from dature.providers._adaptix_compat import AlwaysTrueRequestChecker, LoaderRequest, RequestHandlerRegisterRecord
from dature.type_aliases import JSONValue


def _quotes_value(exc: BaseException, data: JSONValue) -> bool:
    """Whether *exc*'s text actually mentions *data*.

    The reason to record the value at all is that error rendering substitutes it in the
    message (``could not convert string to float: 'abc'``) and points the caret at it in the
    displayed source line. A value the message never quotes — a whole ``dict``/``list``
    handed to a scalar loader, an opaque ``"Bad string format"`` — would not be substituted
    and would only misplace the caret, since masking turns it into the same ``<REDACTED>``
    token every other secret on the line carries.

    Both spellings are checked because loaders quote values with ``!r``, which differs from
    ``str()`` for newlines, tabs and backslashes.
    """
    message = str(exc)
    if isinstance(data, str):
        return bool(data) and (data in message or repr(data) in message)
    return str(data) in message or repr(data) in message


class InputValueProvider(Provider):
    """Attach ``input_value`` to a loader exception whose message quotes the failed value.

    Error messages are masked by replacing ``str(exc.input_value)`` in their text (see
    ``dature.errors.extraction``). adaptix's own errors carry ``input_value``, but a bare
    exception raised by a plain loader (``float("abc")``, ``date.fromisoformat("abc")``,
    ``IPv4Address("abc")``, a user ``type_loaders`` callable, ...) does not — so the raw
    value used to leak into the message in every masking mode. Wrapping each loader at the
    adaptix level covers every loader dature can reach — built-in, format-specific and
    user-supplied — without touching any of their code.

    The exception still propagates unchanged, so its text and every existing error
    classification stay exactly as they were; only ``input_value`` is added, and only when
    nothing has set it yet (the innermost loader wins, since it sees the most specific value).
    """

    @staticmethod
    def _wrap_handler(
        mediator: Mediator[Loader[JSONValue]],
        _request: LoaderRequest,
    ) -> Callable[[JSONValue], JSONValue]:
        next_handler = mediator.provide_from_next()

        def input_value_handler(data: JSONValue) -> JSONValue:
            try:
                return next_handler(data)
            except (LoadError, ExceptionGroup):
                # adaptix errors already carry input_value; a group has no single value.
                raise
            except Exception as exc:
                if not hasattr(exc, "input_value") and _quotes_value(exc, data):
                    exc.input_value = data  # type: ignore[attr-defined]
                raise

        return input_value_handler

    def get_request_handlers(self) -> Sequence[RequestHandlerRegisterRecord]:
        return [(LoaderRequest, AlwaysTrueRequestChecker(), self._wrap_handler)]
