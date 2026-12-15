"""Ask adaptix which key it reads each field from.

The generator must write keys exactly as adaptix's model loader looks for them:
the loader trims a trailing underscore from field names (``type_`` is read from
``type``) and then applies ``name_style``. Both rules live in
``BuiltinStructureMaker._generate_key`` and are not exposed as a standalone
function, so instead of copying them this module lets adaptix build the real
input name layout and records it.

Only the name-mapping providers are installed: value loaders play no part in the
layout, so a retort without them is enough. ``get_loader`` may then fail on the
first field whose type it cannot load — the layout has already been recorded by
that point, and the failure is ignored.
"""

import contextlib
from collections.abc import Mapping
from typing import Any

from adaptix import Loader, Mediator, Retort

from dature.providers._adaptix_compat import (
    InpFieldCrown,
    InputNameLayout,
    InputShape,
    LocatedRequest,
    ModelLoaderProvider,
)
from dature.providers.recipe import get_name_mapping_providers
from dature.type_aliases import FieldMapping, NameStyle


class _LayoutProbe(ModelLoaderProvider):  # type: ignore[no-untyped-call]
    """Record the ``{field name: input key}`` mapping adaptix builds for every model."""

    def __init__(self) -> None:
        super().__init__()
        self.keys: dict[type, dict[str, str]] = {}

    def _fetch_name_layout(
        self,
        mediator: Mediator[Loader[Any]],
        request: LocatedRequest[Loader[Any]],
        shape: InputShape[Any],
    ) -> InputNameLayout:
        layout = super()._fetch_name_layout(mediator, request, shape)
        crown_map = layout.crown.map
        if isinstance(crown_map, Mapping):
            self.keys[request.last_loc.type] = {
                crown.id: key for key, crown in crown_map.items() if isinstance(crown, InpFieldCrown)
            }
        return layout


def input_keys(schema: type, name_style: NameStyle | None, field_mapping: FieldMapping | None) -> dict[str, str]:
    """Return ``{field name: key}`` exactly as adaptix loads *schema*.

    Fields named in *field_mapping* keep their own name here: their aliases are
    matched by dature's ``AliasProvider``, not by adaptix's name mapping.
    """
    probe = _LayoutProbe()
    retort = Retort(recipe=[probe, *get_name_mapping_providers(name_style, field_mapping)])
    # The probe has no value loaders, so ``get_loader`` fails on the first field it
    # cannot load — the layout has already been recorded by that point.
    with contextlib.suppress(Exception):
        retort.get_loader(schema)
    return probe.keys.get(schema, {})
