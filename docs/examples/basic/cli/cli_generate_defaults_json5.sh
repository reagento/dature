dature generate-defaults \
    --schema generate_schema.py:Settings \
    --output "$TMPDIR/app.json5" --force >/dev/null
cat "$TMPDIR/app.json5"
