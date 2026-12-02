dature generate-defaults \
    --schema generate_schema.py:Settings \
    --output "$TMPDIR/.env.example" --force >/dev/null
cat "$TMPDIR/.env.example"
