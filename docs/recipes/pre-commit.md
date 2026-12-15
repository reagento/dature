---
description: >-
  Validate configuration before it ships: run dature validate as a pre-commit hook and as a CI step.
---

# Pre-commit & CI

A config that fails to load should fail before deployment, not inside the first request.
`dature validate` loads a schema from the sources you give it and exits `0` when it is valid,
`1` when a source or field fails, `2` on a usage error — see the full
[exit-code table](../basic/cli.md#validate).

## Valid and invalid config

Both run against the same schema:

```python title="schema.py"
--8<-- "docs/recipes_examples/pre_commit/schema.py"
```

=== "Valid config"

    ```yaml title="sources/valid.yaml"
    --8<-- "docs/recipes_examples/pre_commit/sources/valid.yaml"
    ```

    ```bash
    --8<-- "docs/recipes_examples/pre_commit/validate_ok.sh"
    ```

    Exit code `0`:

    ```text
    --8<-- "docs/recipes_examples/pre_commit/validate_ok.stdout"
    ```

=== "Invalid config"

    ```yaml title="sources/invalid.yaml"
    --8<-- "docs/recipes_examples/pre_commit/sources/invalid.yaml"
    ```

    ```bash
    --8<-- "docs/recipes_examples/pre_commit/validate_fail.sh"
    ```

    Exit code `1`, and stderr holds dature's normal error report — field path, source file
    and line, with the value redacted:

    ```text
    --8<-- "docs/recipes_examples/pre_commit/validate_fail.stderr"
    ```

## pre-commit hook

`pre-commit` (and `prek`) can run any command as a local hook; a failing validation fails the
commit. This one assumes the config is `config.yaml` in the repository root:

```yaml title=".pre-commit-config.yaml"
repos:
  - repo: local
    hooks:
      - id: dature-validate
        name: validate config
        entry: dature validate --schema schema:Settings --source 'type=dature.Yaml12Source,file=config.yaml'
        language: system
        files: ^config\.yaml$
        pass_filenames: false
```

`language: system` runs the hook in your project environment, so dature (with
`dature[yaml]`) must be installed there and the schema module importable from the repository
root.

## CI step

The same command gates a deploy in GitHub Actions or any other CI:

```yaml title=".github/workflows/ci.yml"
- name: Validate config
  run: |
    pip install 'dature[yaml]'
    dature validate \
      --schema schema:Settings \
      --source 'type=dature.Yaml12Source,file=config.yaml'
```

The hook and the CI step are illustrative; the two `.sh` examples above run in CI. Every global
flag of `dature validate --help` maps 1-to-1 to a `dature.load()` parameter; see
[CLI](../basic/cli.md).

## Related

- [CLI](../basic/cli.md) — `inspect`, `validate`, `generate-defaults`
- [Config Search](../advanced/config-search.md) — validate a config found by discovery
