#!/usr/bin/env bash
set -euo pipefail

# Optional prerelease tags for td-skills. Marketplace updates ship from main.
# Tagging requires the GitHub CLI and a maintainer listed in .github/maintainers.yml.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MAINTAINERS_FILE="$REPO_ROOT/.github/maintainers.yml"

die() { echo "error: $*" >&2; exit 1; }
log() { echo ":: $*"; }
run() { echo "\$ $*"; "$@"; }

confirm() {
  printf "%s [y/N] " "$1"
  read -r answer
  [[ "$answer" =~ ^[Yy]$ ]] || die "Aborted"
}

check_maintainer() {
  log "Checking maintainer access..."
  local user
  user="$(gh api user --jq '.login' 2>/dev/null)" || die "Not authenticated. Run: gh auth login"
  grep -qE "^\s*-\s*${user}\s*$" "$MAINTAINERS_FILE" || die "'$user' is not a maintainer"
  log "Authenticated as $user"
}

run_trigger_tests() {
  local test_script="$REPO_ROOT/tests/run-tests.sh"
  if [[ ! -x "$test_script" ]]; then
    log "Skipping trigger tests (script not found)"
    return 0
  fi

  log "Running skill trigger tests..."
  if ! "$test_script"; then
    echo ""
    die "Trigger tests failed. Fix skill descriptions before releasing."
  fi
  log "All trigger tests passed"
}

ensure_main() {
  [[ "$(git branch --show-current)" == "main" ]] || die "Must be on main branch"
  log "Fetching origin..."
  git fetch origin --tags
  git diff --quiet origin/main..HEAD || die "Local main diverges from origin. Push or reset first."
  log "Main is up to date"
}

cmd_default() {
  check_maintainer
  ensure_main

  log "Computing next version..."
  local all_tags; all_tags="$(git tag -l 'v*' --sort=-v:refname)"
  local ym; ym="$(date +%Y.%-m)"

  # Compute next version from tags for this month
  local latest_month_tag; latest_month_tag="$(echo "$all_tags" | grep "^v${ym}\." | head -1 || true)"
  local version
  if [[ -n "$latest_month_tag" ]]; then
    local patch; patch="$(echo "$latest_month_tag" | sed -E 's/^v[0-9]+\.[0-9]+\.([0-9]+)$/\1/')"
    version="v${ym}.$((patch + 1))"
  else
    version="v${ym}.0"
  fi

  local prev; prev="$(echo "$all_tags" | head -1)"

  echo ""
  echo "  version:  $version"
  [[ -n "$prev" ]] && echo "  previous: $prev"
  echo ""
  confirm "Tag and push $version?"

  run git tag -a "$version" -m "$version"
  run git push origin "$version"

  echo ""
  echo "Done! GitHub Action will create the prerelease."
  echo "  https://github.com/$(gh repo view --json nameWithOwner -q .nameWithOwner)/releases/tag/$version"
}

cmd_status() {
  local refs main
  refs=$(git ls-remote --refs --sort=-version:refname origin refs/heads/main 'refs/tags/v*')
  main=$(awk '$2 == "refs/heads/main" { print $1 }' <<< "$refs")
  [[ -n "$main" ]] || die "Cannot find main on origin"

  echo "main: ${main:0:7}"
  echo "Latest tags:"
  awk 'sub("^refs/tags/", "", $2) { print $2; if (++n == 5) exit }' <<< "$refs"
}

# --- Main ---
case "${1:-}" in
  test)    run_trigger_tests ;;
  status)  cmd_status ;;
  -h|--help)
    echo "Usage: $0 [test|status]"
    echo "  (no args)  Tag a prerelease on main"
    echo "  test       Run trigger tests only (no tag)"
    echo "  status     Show origin/main and recent tags"
    ;;
  "") cmd_default ;;
  *)  die "Unknown command: $1" ;;
esac
