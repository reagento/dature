dature generate-defaults \
    --schema generate_schema.py:Settings \
    --output "$TMPDIR/app.yaml" --force >/dev/null
cat "$TMPDIR/app.yaml"
