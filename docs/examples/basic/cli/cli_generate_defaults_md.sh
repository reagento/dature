dature generate-defaults \
    --schema generate_schema.py:Settings \
    --output "$TMPDIR/secrets.md" --force >/dev/null
cat "$TMPDIR/secrets.md"
