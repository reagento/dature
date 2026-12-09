printf 'APP_API_KEY=s3cr3t\nAPP_NAME=\nAPP_OLD_EMPTY=\nAPP_LEGACY_MODE=compat\n' > "$TMPDIR/merge.env"
dature generate-defaults \
    --schema generate_schema.py:Settings \
    --output "$TMPDIR/merge.env" >/dev/null
cat "$TMPDIR/merge.env"
