# generate_schema_docs.py needs field(doc=...), which requires Python 3.14+.
if ! "${PYTHON:-python3}" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 14) else 1)' 2>/dev/null; then
    exit 77
fi

dature generate-defaults \
    --schema generate_schema_docs.py:Settings \
    --output "$TMPDIR/.env.example" --force >/dev/null
cat "$TMPDIR/.env.example"
