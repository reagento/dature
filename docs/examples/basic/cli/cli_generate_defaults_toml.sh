dature generate-defaults \
    --schema generate_schema.py:Settings \
    --output "$TMPDIR/app.toml" --force >/dev/null
cat "$TMPDIR/app.toml"
