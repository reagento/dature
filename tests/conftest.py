"""Pytest configuration and shared fixtures."""

import importlib
import sys
import time
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest
import time_machine

from dature.config import default_config
from dature.reloading.scheduler import Scheduler
from tests.example_helpers import make_dature_shim


@pytest.fixture
def time_control() -> Generator[time_machine.Traveller, None, None]:
    """Freeze wall-clock via ``time_machine`` AND bridge ``time.monotonic`` /
    ``time.perf_counter`` to it so that ``traveller.shift(seconds)`` advances
    both clocks consistently. Returns the underlying ``time_machine`` traveller.
    """
    mono_start = 1_000_000.0

    with time_machine.travel("2024-01-01 00:00:00", tick=False) as traveller:
        wall_start = time.time()

        def fake_monotonic() -> float:
            return mono_start + (time.time() - wall_start)

        def fake_monotonic_ns() -> int:
            return int(fake_monotonic() * 1e9)

        with (
            patch("time.monotonic", side_effect=fake_monotonic),
            patch("time.monotonic_ns", side_effect=fake_monotonic_ns),
            patch("time.perf_counter", side_effect=fake_monotonic),
        ):
            yield traveller


@pytest.fixture(scope="session")
def dature_shim_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Provide a directory with a ``dature`` shim that proxies to ``python -m dature.cli``.

    Put on ``PATH`` for ``.sh`` example/recipe scripts.
    """
    return make_dature_shim(tmp_path_factory.mktemp("dature-shim"))


@pytest.fixture
def examples_dir() -> Path:
    """Return path to examples directory."""
    return Path(__file__).parent.parent / "examples"


@pytest.fixture
def fixtures_dir() -> Path:
    """Return path to fixtures directory."""
    return Path(__file__).parent / "fixtures"


# ENV fixtures
@pytest.fixture
def prefixed_env_file(fixtures_dir: Path) -> Path:
    """Path to .env file with APP_ prefix."""
    return fixtures_dir / "prefixed.env"


@pytest.fixture
def custom_separator_env_file(fixtures_dir: Path) -> Path:
    """Path to .env file with custom separator (dot instead of __)."""
    return fixtures_dir / "custom_separator.env"


@pytest.fixture
def all_types_env_file(examples_dir: Path) -> Path:
    """Path to all_types.env file."""
    return examples_dir / "sources" / "all_types.env"


# YAML fixtures
@pytest.fixture
def yaml_config_with_env_vars_file(fixtures_dir: Path) -> Path:
    """Path to YAML config file with environment variable substitution."""
    return fixtures_dir / "config_with_env_vars.yaml"


@pytest.fixture
def prefixed_yaml_file(fixtures_dir: Path) -> Path:
    """Path to YAML file with prefix."""
    return fixtures_dir / "prefixed.yaml"


@pytest.fixture
def all_types_yaml11_file(examples_dir: Path) -> Path:
    """Path to all_types YAML 1.1 file."""
    return examples_dir / "sources" / "all_types_yaml11.yaml"


@pytest.fixture
def all_types_yaml12_file(examples_dir: Path) -> Path:
    """Path to all_types YAML 1.2 file."""
    return examples_dir / "sources" / "all_types_yaml12.yaml"


# JSON fixtures
@pytest.fixture
def prefixed_json_file(fixtures_dir: Path) -> Path:
    """Path to JSON file with prefix."""
    return fixtures_dir / "prefixed.json"


@pytest.fixture
def all_types_json_file(examples_dir: Path) -> Path:
    """Path to all_types.json file."""
    return examples_dir / "sources" / "all_types.json"


# JSON5 fixtures
@pytest.fixture
def prefixed_json5_file(fixtures_dir: Path) -> Path:
    """Path to JSON5 file with prefix."""
    return fixtures_dir / "prefixed.json5"


@pytest.fixture
def all_types_json5_file(examples_dir: Path) -> Path:
    """Path to all_types.json5 file."""
    return examples_dir / "sources" / "all_types.json5"


# TOML fixtures
@pytest.fixture
def prefixed_toml_file(fixtures_dir: Path) -> Path:
    """Path to TOML file with prefix."""
    return fixtures_dir / "prefixed.toml"


@pytest.fixture
def all_types_toml10_file(examples_dir: Path) -> Path:
    """Path to all_types TOML 1.0 file."""
    return examples_dir / "sources" / "all_types_toml10.toml"


@pytest.fixture
def all_types_toml11_file(examples_dir: Path) -> Path:
    """Path to all_types TOML 1.1 file."""
    return examples_dir / "sources" / "all_types_toml11.toml"


@pytest.fixture
def array_of_tables_toml_file(fixtures_dir: Path) -> Path:
    return fixtures_dir / "array_of_tables.toml"


@pytest.fixture
def array_of_tables_error_first_toml_file(fixtures_dir: Path) -> Path:
    return fixtures_dir / "array_of_tables_error_first.toml"


@pytest.fixture
def array_of_tables_error_last_toml_file(fixtures_dir: Path) -> Path:
    return fixtures_dir / "array_of_tables_error_last.toml"


# INI fixtures
@pytest.fixture
def ini_sections_file(fixtures_dir: Path) -> Path:
    """Path to INI file with multiple sections and DEFAULT inheritance."""
    return fixtures_dir / "sections.ini"


@pytest.fixture
def prefixed_ini_file(fixtures_dir: Path) -> Path:
    """Path to INI file with prefix."""
    return fixtures_dir / "prefixed.ini"


@pytest.fixture
def all_types_ini_file(examples_dir: Path) -> Path:
    """Path to all_types.ini file."""
    return examples_dir / "sources" / "all_types.ini"


# Docker secrets fixtures
@pytest.fixture
def all_types_docker_secrets_dir(examples_dir: Path) -> Path:
    """Path to all_types_docker_secrets directory."""
    return examples_dir / "sources" / "all_types_docker_secrets"


# Vault fixtures
@pytest.fixture
def all_types_vault_file(examples_dir: Path) -> Path:
    """Path to all_types_vault.json file."""
    return examples_dir / "sources" / "all_types_vault.json"


# AWS fixtures
@pytest.fixture
def all_types_ssm_file(examples_dir: Path) -> Path:
    """Path to all_types_ssm.json file."""
    return examples_dir / "sources" / "all_types_ssm.json"


@pytest.fixture
def all_types_ssm_kv_file(examples_dir: Path) -> Path:
    """Path to all_types_ssm_kv.json file."""
    return examples_dir / "sources" / "all_types_ssm_kv.json"


@pytest.fixture
def all_types_secrets_manager_file(examples_dir: Path) -> Path:
    """Path to all_types_secrets_manager.json file."""
    return examples_dir / "sources" / "all_types_secrets_manager.json"


# Consul fixtures
@pytest.fixture
def all_types_consul_kv_file(examples_dir: Path) -> Path:
    """Path to all_types_consul_kv.json file."""
    return examples_dir / "sources" / "all_types_consul_kv.json"


# etcd fixtures
@pytest.fixture
def all_types_etcd_kv_file(examples_dir: Path) -> Path:
    """Path to all_types_etcd_kv.json file."""
    return examples_dir / "sources" / "all_types_etcd_kv.json"


# ZooKeeper fixtures
@pytest.fixture
def all_types_zookeeper_kv_file(examples_dir: Path) -> Path:
    """Path to all_types_zookeeper_kv.json file."""
    return examples_dir / "sources" / "all_types_zookeeper_kv.json"


# Azure App Configuration fixtures
@pytest.fixture
def all_types_azure_app_config_file(examples_dir: Path) -> Path:
    """Path to all_types_azure_app_config.json file."""
    return examples_dir / "sources" / "all_types_azure_app_config.json"


# Azure Key Vault fixtures
@pytest.fixture
def all_types_azure_key_vault_file(examples_dir: Path) -> Path:
    """Path to all_types_azure_key_vault.json file."""
    return examples_dir / "sources" / "all_types_azure_key_vault.json"


# GCP Secret Manager fixtures
@pytest.fixture
def all_types_gcp_secret_manager_file(examples_dir: Path) -> Path:
    """Path to all_types_gcp_secret_manager.json file."""
    return examples_dir / "sources" / "all_types_gcp_secret_manager.json"


def _bind_to_parent(name: str, module: object) -> None:
    """Point the parent package's attribute for the submodule *name* at *module*."""
    parent_name, _, attribute = name.rpartition(".")
    parent = sys.modules.get(parent_name)
    if parent is not None:
        setattr(parent, attribute, module)


@pytest.fixture
def block_import() -> Callable[..., AbstractContextManager[None]]:
    """Make ``import <module_name>`` fail inside the ``with`` block.

    By default every ``dature.*`` module is evicted from ``sys.modules`` for the duration of the
    block, so that nothing ``dature`` cached at import time about the dependency survives. That
    is what optional-extra tests (``hvac``, ``kazoo``...) need.

    The eviction detaches the *already imported* ``dature`` classes from their modules:
    ``typing.get_type_hints`` resolves string annotations such as ``Source.prefix`` through
    ``sys.modules[cls.__module__]`` and fails with ``NameError``. Tests that load a config inside
    the block with classes imported up front must pass ``clean_dature=False``.
    """
    real_import_module = importlib.import_module

    def _block(module_name: str, *, clean_dature: bool = True) -> AbstractContextManager[None]:
        @contextmanager
        def _ctx() -> Generator[None]:
            evicted_dature: dict[str, object] = {}
            if clean_dature:
                evicted_dature = {key: sys.modules.pop(key) for key in list(sys.modules) if key.startswith("dature.")}

            # Drop any cached entry so require_dep's import_module() actually goes through the
            # patch below — otherwise a previously-imported module short-circuits the block.
            removed = {
                key: sys.modules.pop(key)
                for key in list(sys.modules)
                if key == module_name or key.startswith(module_name + ".")
            }

            # ``require_dep`` resolves the dependency via ``importlib.import_module``, which
            # never calls ``builtins.__import__`` for the top-level name — patching only the
            # builtin would miss it (confirmed: it "worked" for etcd3gw only by accident,
            # because etcd3gw's own __init__.py does *absolute* internal imports that happen
            # to route through __import__; kazoo's relative internal import doesn't).
            def _blocker_import_module(name: str, *args: object, **kwargs: object) -> object:
                if name == module_name or name.startswith(module_name + "."):
                    msg = f"No module named '{module_name}'"
                    raise ImportError(msg)
                return real_import_module(name, *args, **kwargs)

            # ``None`` in ``sys.modules`` makes a plain ``import <module_name>`` statement raise
            # ``ImportError`` too, covering code that does not go through ``import_module``.
            blocked = {**dict.fromkeys(removed, None), module_name: None}

            try:
                with (
                    patch("importlib.import_module", side_effect=_blocker_import_module),
                    patch.dict(sys.modules, blocked),
                ):
                    yield
            finally:
                # Must run after ``patch.dict`` exits: it restores the "key absent" state it saw
                # on entry, which would otherwise undo the restoration below.
                sys.modules.update(evicted_dature)
                sys.modules.update(removed)
                # ``sys.modules`` is only half of the state: importing a submodule also binds it as
                # an attribute of its parent package, so ``dature.sources.base`` would keep naming
                # the copy imported inside the block (with its own classes) after the original is
                # back in ``sys.modules``.
                for key, module in evicted_dature.items():
                    _bind_to_parent(key, module)

        return _ctx()

    return _block


@pytest.fixture
def _reset_config() -> Generator[None]:
    default_config.cache_clear()
    yield
    default_config.cache_clear()


@pytest.fixture
def _no_global_masking(monkeypatch: pytest.MonkeyPatch, _reset_config: None) -> None:
    """Disable the process-wide default masking mode via ``DATURE_*``.

    For tests that aren't about masking — lets error/report assertions compare literal,
    unredacted values (the default mode masks every string).
    """
    monkeypatch.setenv("DATURE_MASKING__MASKING_MODE", "none")
    default_config.cache_clear()
    # Force the reload now, outside the test body — otherwise the first default_config() call
    # inside the test (e.g. under caplog.at_level) would emit the bootstrap EnvSource's own
    # debug/info log lines, polluting log-content assertions that don't expect them.
    default_config()


@pytest.fixture
def scheduler() -> Generator[Scheduler]:
    """A private ``Scheduler`` for tests that start a real trigger.

    Injected via ``ReloadTrigger(..., scheduler=scheduler)``/``FixedIntervalTrigger(...)``/
    ``FileWatchTrigger(...)`` instead of touching the process-wide default — isolation by
    construction, no cleanup of shared state needed.
    """
    sched = Scheduler()
    yield sched
    sched.shutdown()
