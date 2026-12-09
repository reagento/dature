import importlib.util
import sys
from pathlib import Path
from typing import Any

from dature.cli.parsing import CliGenerateDefaultsArgs
from dature.generation.discovery import collect_python_files
from dature.generation.generate import GenerationError, generate
from dature.generation.importing import ImportedModule, import_module_reporting
from dature.generation.update import ExistingFileError
from dature.generation.writers import format_for, supported_formats


def _fail(message: str, code: int) -> int:
    """Print ``error: <message>`` to stderr and return *code* as the exit status."""
    print(f"error: {message}", file=sys.stderr)
    return code


def _module_file(module_ref: str) -> tuple[Path, str | None]:
    """Locate the file a ``--schema`` module reference names, and its import name.

    A reference naming a file is imported from that file; anything else is a dotted
    import path, and it keeps its own name so package relative imports resolve.
    """
    if Path(module_ref).is_file():
        return Path(module_ref).resolve(), None

    try:
        found = importlib.util.find_spec(module_ref)
    except Exception as exc:  # find_spec imports the parent packages, which may raise anything
        msg = f"Cannot import module {module_ref!r}: {type(exc).__name__}: {exc}"
        raise GenerationError(msg) from exc
    if found is None or found.origin is None:
        msg = f"Cannot import module {module_ref!r}"
        raise GenerationError(msg)
    return Path(found.origin).resolve(), module_ref


def _resolve_explicit_schema(spec: str) -> tuple[ImportedModule, type]:
    """Turn a ``--schema`` value into ``(imported module, schema class)``.

    The colon is the only separator, as for the other commands; what follows it may
    be a nested attribute (``myapp:Container.Settings``).
    """
    module_ref, separator, attr = spec.rpartition(":")
    # A Windows drive letter ("C:\\cfg.py") also contains a colon; an attribute never has a path separator.
    if not separator or "/" in attr or "\\" in attr:
        msg = f"Invalid --schema value {spec!r}: expected 'path/to/config.py:ClassName'"
        raise GenerationError(msg)
    if not attr:
        msg = f"Invalid --schema value {spec!r}: missing attribute name after ':'"
        raise GenerationError(msg)

    path, module_name = _module_file(module_ref)
    module, error = import_module_reporting(path, module_name=module_name)
    if module is None:
        msg = f"Could not import module for {module_ref!r}: {error}"
        raise GenerationError(msg)

    schema: Any = module
    for part in attr.split("."):
        schema = getattr(schema, part, None)
        if schema is None:
            reason = f" (the module failed to import: {error})" if error else ""
            msg = f"{module_ref} has no attribute {attr!r}{reason}"
            raise GenerationError(msg)
    if not isinstance(schema, type) or not hasattr(schema, "__dataclass_fields__"):
        msg = f"{spec!r} is not a dataclass"
        raise GenerationError(msg)
    return ImportedModule(path=path, module=module, label=module_ref, error=error), schema


def _import_scanned(path: Path) -> ImportedModule:
    """Import one file found by ``--path``, keeping the reason when the import fails."""
    module, error = import_module_reporting(path)
    return ImportedModule(path=path, module=module, label=str(path), error=error)


def _collect_inputs(args: CliGenerateDefaultsArgs) -> tuple[list[ImportedModule], list[type]]:
    """Resolve ``--schema``/``--path`` into the modules to scan and explicitly requested schemas.

    Argparse already guarantees exactly one of the two, so no check is needed here.
    """
    if args.exclude and not args.path:
        msg = "--exclude only applies to --path"
        raise GenerationError(msg)

    if args.path:
        root = Path(args.path)
        if not root.exists():
            msg = f"--path {root}: no such directory"
            raise GenerationError(msg)
        scanned = collect_python_files(root, exclude=args.exclude or ()) if root.is_dir() else [root]
        if not scanned:
            msg = f"--path {root}: no Python files found"
            raise GenerationError(msg)
        # The project root makes ``from myapp.x import y`` resolvable in nested files; it is
        # appended so that it never shadows an installed package.
        project_root = str((root if root.is_dir() else root.parent).resolve())
        if project_root not in sys.path:
            sys.path.append(project_root)
        return [_import_scanned(path) for path in scanned], []

    modules: list[ImportedModule] = []
    schemas: list[type] = []
    for spec in args.schema or ():
        imported, schema = _resolve_explicit_schema(spec)
        if imported.path not in {module.path for module in modules}:
            modules.append(imported)
        schemas.append(schema)
    return modules, schemas


def _existing_text(output: Path, *, force: bool) -> str | None:
    """The file to merge into, or ``None`` when there is none or ``--force`` asks to start from scratch."""
    if force or not output.exists():
        return None
    try:
        return output.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"cannot read the existing file: {exc}"
        raise ExistingFileError(msg) from exc


def _write(output: Path, text: str) -> int | None:
    """Write *text* to *output*; returns an exit code only when that fails."""
    # Encode before touching the file: ``write_text`` truncates first, so a value that
    # cannot be encoded (bytes that are not UTF-8) would leave an existing file empty.
    try:
        payload = text.encode("utf-8")
    except UnicodeEncodeError as exc:
        return _fail(f"the generated text cannot be written as UTF-8: {exc}", 1)

    try:
        output.write_bytes(payload)
    except OSError as exc:
        return _fail(str(exc), 1)
    return None


def cmd_generate_defaults(args: CliGenerateDefaultsArgs) -> int:
    """Run ``dature generate-defaults``; returns the process exit code."""
    output = Path(args.output)

    # An unknown extension is a usage error, not a generation failure: it is a bad
    # command line, and the user can fix it without touching the project.
    fmt = format_for(output.name)
    if fmt is None:
        return _fail(f"unsupported output format for {output.name!r}. Supported: {supported_formats()}", 2)

    try:
        modules, schemas = _collect_inputs(args)
    except GenerationError as exc:
        return _fail(str(exc), 2)

    try:
        existing_text = _existing_text(output, force=args.force)
        result = generate(modules, fmt, explicit_schemas=schemas, existing_text=existing_text)
    except ExistingFileError as exc:
        return _fail(f"{output}: {exc} — fix it or pass --force to overwrite it", 1)
    except (GenerationError, ValueError, TypeError, ImportError) as exc:
        return _fail(str(exc), 1)
    except Exception as exc:  # noqa: BLE001 — a CLI reports any failure as a message, not a traceback
        return _fail(f"{type(exc).__name__}: {exc}", 1)

    if result.warnings:
        sys.stderr.write("".join(f"warning: {warning}\n" for warning in result.warnings))

    if (code := _write(output, result.text)) is not None:
        return code

    schemas_label = ", ".join(result.schemas)
    verb = "Updated" if result.merged else "Generated"
    print(f"{verb} {output} from {len(result.schemas)} schema(s): {schemas_label}")
    return 0
