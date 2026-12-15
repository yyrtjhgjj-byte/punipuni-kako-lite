#!/bin/bash
# Update the lite mirror and force-push gh-pages as a single amended commit.
set -euo pipefail
cd "$(dirname "$0")"
python3 update.py --site site
cd site
git config user.name "yyrtjhgjj-byte"
git config user.email "yyrtjhgjj-byte@users.noreply.github.com"
git add -A
if git diff --cached --quiet; then
  echo "no changes"
  exit 0
fi
git commit --amend -m "mirror update $(date -u +%Y-%m-%dT%H:%M:%SZ)" --no-edit -q
git push --force -q origin HEAD:gh-pages
echo "pushed"
