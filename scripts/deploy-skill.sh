#!/usr/bin/env bash
# deploy-skill.sh — Deploy Open Trade skill to ZeroClaw workspace
# Creates symlinks from ~/.zeroclaw/workspace/skills/open-trade/ → repo zeroclaw/

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SKILL_SRC="$REPO_ROOT/zeroclaw"
SKILL_DST="$HOME/.zeroclaw/workspace/skills/open-trade"

echo "==> Deploying Open Trade skill to ZeroClaw"
echo "    Source: $SKILL_SRC"
echo "    Target: $SKILL_DST"

# Validate source files exist
for f in SKILL.toml SKILL.md; do
    if [ ! -f "$SKILL_SRC/$f" ]; then
        echo "ERROR: $SKILL_SRC/$f not found" >&2
        exit 1
    fi
done

# Create target directory
mkdir -p "$SKILL_DST"

# Patch working_dir in SKILL.toml to match current repo location
ESCAPED_REPO=$(echo "$REPO_ROOT" | sed 's/[&/\]/\\&/g')
TEMP_TOML=$(mktemp)
sed "s|working_dir = \".*\"|working_dir = \"$ESCAPED_REPO\"|g" "$SKILL_SRC/SKILL.toml" > "$TEMP_TOML"
sed -i "s|cd /root/develop/open-trade &&|cd $ESCAPED_REPO \&\&|g" "$TEMP_TOML"

# Deploy SKILL.toml (copy with patched paths)
cp "$TEMP_TOML" "$SKILL_DST/SKILL.toml"
rm -f "$TEMP_TOML"

# Deploy SKILL.md (symlink)
if [ -L "$SKILL_DST/SKILL.md" ] || [ -f "$SKILL_DST/SKILL.md" ]; then
    rm -f "$SKILL_DST/SKILL.md"
fi
ln -s "$SKILL_SRC/SKILL.md" "$SKILL_DST/SKILL.md" 2>/dev/null || \
    cp "$SKILL_SRC/SKILL.md" "$SKILL_DST/SKILL.md"

# Validate deployment
echo ""
echo "==> Validating deployment..."
for f in SKILL.toml SKILL.md; do
    if [ -r "$SKILL_DST/$f" ]; then
        echo "    ✓ $f deployed"
    else
        echo "    ✗ $f FAILED" >&2
        exit 1
    fi
done

echo ""
echo "==> Open Trade skill deployed successfully!"
echo "    Working directory: $REPO_ROOT"
