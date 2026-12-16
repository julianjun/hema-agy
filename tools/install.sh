#!/usr/bin/env bash
# Research Harness installer — flat skill symlinks + a managed manifest. Never deletes user files.
#
#   bash tools/install.sh [--target codex|claude|antigravity|all] [--scope project|global]
#                         [--project DIR] [--pack NAME] [--uninstall] [--dry-run] [--no-bin] [--no-agent]
#
# Skill directories (one symlink per skill: <dir>/<skill> -> <repo>/skills/<skill>):
#   project scope: codex + antigravity → <project>/.agents/skills     claude → <project>/.claude/skills
#   global scope:  codex → ~/.agents/skills   claude → ~/.claude/skills   antigravity → ~/.gemini/config/skills
#   (override with RH_CODEX_SKILLS_DIR / RH_CLAUDE_SKILLS_DIR / RH_AGY_SKILLS_DIR)
# Also (unless disabled): ~/.local/bin/rh -> <repo>/bin/rh, and the read-only agy agent profile
#   ~/.gemini/config/agents/rh-readonly.md (override dir with RH_AGY_AGENTS_DIR); both are shared by
#   all projects and are only removed by a --scope global --uninstall.
# Every link created is recorded in a manifest (<skills dir>/.research-harness.tsv, or
# ~/.config/research-harness/install-manifest.tsv for bin/agent). --uninstall removes only links
# that are still recorded there AND still point at this repository.
set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
TARGET="all"
SCOPE="project"
PACKS=()
PROJECT="$PWD"
UNINSTALL=0
DRY=0
WITH_BIN=1
WITH_AGENT=1
MANIFEST_NAME=".research-harness.tsv"
GLOBAL_MANIFEST="${XDG_CONFIG_HOME:-$HOME/.config}/research-harness/install-manifest.tsv"
CONFLICTS=0

usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; }
say() { printf '%s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 2; }
run() { if [ "$DRY" = 1 ]; then say "  [dry-run] $*"; else "$@"; fi; }

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="${2:-}"; shift 2 ;;
    --scope) SCOPE="${2:-}"; shift 2 ;;
    --pack) PACKS+=("${2:-}"); shift 2 ;;
    --project) PROJECT="${2:-}"; shift 2 ;;
    --uninstall) UNINSTALL=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --no-bin) WITH_BIN=0; shift ;;
    --no-agent) WITH_AGENT=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown option: $1 (see --help)" ;;
  esac
done
case "$TARGET" in codex|claude|antigravity|all) ;; *) die "--target must be codex|claude|antigravity|all" ;; esac
case "$SCOPE" in project|global) ;; *) die "--scope must be project|global" ;; esac
[ -d "$PROJECT" ] || die "project directory not found: $PROJECT"
PROJECT="$(cd "$PROJECT" && pwd)"
if (( ${#PACKS[@]} )); then
  [[ "$SCOPE" == project && "$UNINSTALL" == 0 ]] || die "--pack requires project installation"
  for name in "${PACKS[@]}"; do
    [[ "$name" =~ ^[a-z0-9][a-z0-9_-]*$ && -f "$REPO/packs/$name/pack.json" ]] || die "unknown pack: $name"
  done
fi

if [ "$UNINSTALL" = 0 ]; then
  command -v python3 >/dev/null 2>&1 || die "python3 not found (need Python >= 3.9)"
  python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || die "Python >= 3.9 required"
fi
if [ "$SCOPE" = project ] && [ "$PROJECT" = "$REPO" ]; then
  die "refusing to install into the harness repository itself; cd into your research project or pass --project"
fi

skills_dir_for() {  # $1 = codex|claude|antigravity
  if [ "$SCOPE" = project ]; then
    case "$1" in claude) echo "$PROJECT/.claude/skills" ;; *) echo "$PROJECT/.agents/skills" ;; esac
  else
    case "$1" in
      codex) echo "${RH_CODEX_SKILLS_DIR:-$HOME/.agents/skills}" ;;
      claude) echo "${RH_CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}" ;;
      antigravity) echo "${RH_AGY_SKILLS_DIR:-$HOME/.gemini/config/skills}" ;;
    esac
  fi
}

targets() { if [ "$TARGET" = all ]; then echo "codex claude antigravity"; else echo "$TARGET"; fi; }

# unique skill directories for the selected targets (codex and antigravity share .agents/skills in a project)
DIRS=()
for t in $(targets); do
  d="$(skills_dir_for "$t")"
  dup=0
  for x in "${DIRS[@]+"${DIRS[@]}"}"; do [ "$x" = "$d" ] && dup=1; done
  [ "$dup" = 0 ] && DIRS+=("$d")
done

record() {  # manifest, link, target
  [ "$DRY" = 1 ] && return 0
  mkdir -p "$(dirname "$1")"
  touch "$1"
  if ! grep -qxF "$2	$3" "$1"; then printf '%s\t%s\n' "$2" "$3" >> "$1"; fi
}

link_one() {  # link, target, manifest  → creates/keeps a symlink, never replaces foreign files
  local link="$1" target="$2" manifest="$3"
  if [ -L "$link" ]; then
    if [ "$(readlink "$link")" = "$target" ]; then
      record "$manifest" "$link" "$target"; say "  = $link"; return 0
    fi
    say "  ! $link is a symlink to $(readlink "$link") — left untouched"; CONFLICTS=$((CONFLICTS + 1)); return 0
  fi
  if [ -e "$link" ]; then
    say "  ! $link already exists (not ours) — left untouched"; CONFLICTS=$((CONFLICTS + 1)); return 0
  fi
  run mkdir -p "$(dirname "$link")"
  run ln -s "$target" "$link"
  record "$manifest" "$link" "$target"
  say "  + $link -> $target"
}

unlink_from_manifest() {  # manifest
  local manifest="$1" link target kept=()
  [ -f "$manifest" ] || return 0
  while IFS=$'\t' read -r link target; do
    [ -n "$link" ] || continue
    if [ -L "$link" ] && [ "$(readlink "$link")" = "$target" ]; then
      run rm -f -- "$link"; say "  - $link"
    elif [ -e "$link" ] || [ -L "$link" ]; then
      say "  ! $link changed since install — left untouched"; kept+=("$link	$target")
    fi
  done < "$manifest"
  if [ "$DRY" = 0 ]; then
    if [ "${#kept[@]}" -gt 0 ]; then printf '%s\n' "${kept[@]}" > "$manifest"; else rm -f -- "$manifest"; fi
  fi
}

prune_stale() {  # manifest → drop our links whose skill was renamed/removed in this repo (e.g. workspace-init → research-copilot)
  local manifest="$1" link target kept=()
  [ -f "$manifest" ] || return 0
  while IFS=$'\t' read -r link target; do
    [ -n "$link" ] || continue
    case "$target" in
      "$REPO"/skills/*)
        if [ ! -d "$target" ] && [ -L "$link" ] && [ "$(readlink "$link")" = "$target" ]; then
          run rm -f -- "$link"; say "  - $link (skill no longer exists)"; continue
        fi ;;
    esac
    kept+=("$link	$target")
  done < "$manifest"
  if [ "$DRY" = 0 ]; then
    if [ "${#kept[@]}" -gt 0 ]; then printf '%s\n' "${kept[@]}" > "$manifest"; else rm -f -- "$manifest"; fi
  fi
}

want_agent() { [ "$WITH_AGENT" = 1 ] && { [ "$TARGET" = all ] || [ "$TARGET" = antigravity ] || command -v agy >/dev/null 2>&1; }; }

# Codex may skip links outside the workspace. Keep the fallback in step on reinstall.
if [ "$SCOPE" = project ] && { [ "$TARGET" = all ] || [ "$TARGET" = codex ]; }; then
  run python3 -I -B "$REPO/rh/skillcopy.py" "$PROJECT" "$UNINSTALL" || CONFLICTS=$((CONFLICTS + 1))
fi

if [ "$UNINSTALL" = 1 ]; then
  say "Uninstalling research-harness links (scope=$SCOPE, target=$TARGET)"
  for d in "${DIRS[@]}"; do unlink_from_manifest "$d/$MANIFEST_NAME"; done
  if [ "$SCOPE" = global ]; then
    unlink_from_manifest "$GLOBAL_MANIFEST"   # ~/.local/bin/rh and the agy agent profile
  else
    say "  (kept ~/.local/bin/rh and the agy agent profile: other projects may use them; remove with --scope global --uninstall)"
  fi
  [ "$CONFLICTS" -gt 0 ] && exit 1
  say "Done. Your own skills and files were not touched."
  exit 0
fi

say "Installing research-harness from $REPO (scope=$SCOPE, target=$TARGET)"
SKILLS=()
for s in "$REPO"/skills/*/SKILL.md; do SKILLS+=("$(basename "$(dirname "$s")")"); done
[ "${#SKILLS[@]}" -gt 0 ] || die "no skills found under $REPO/skills"

for d in "${DIRS[@]}"; do
  say "Skills → $d"
  prune_stale "$d/$MANIFEST_NAME"
  for s in "${SKILLS[@]}"; do link_one "$d/$s" "$REPO/skills/$s" "$d/$MANIFEST_NAME"; done
done

if [ "$WITH_BIN" = 1 ]; then
  say "CLI → ~/.local/bin/rh"
  run chmod +x "$REPO/bin/rh"
  link_one "$HOME/.local/bin/rh" "$REPO/bin/rh" "$GLOBAL_MANIFEST"
  case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) say "  note: add ~/.local/bin to PATH, e.g. echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc" ;; esac
fi

if want_agent; then
  agents_dir="${RH_AGY_AGENTS_DIR:-$HOME/.gemini/config/agents}"
  say "agy read-only agent profile → $agents_dir"
  link_one "$agents_dir/rh-readonly.md" "$REPO/agents/antigravity/rh-readonly.md" "$GLOBAL_MANIFEST"
fi

say ""
if [ "$CONFLICTS" -gt 0 ]; then
  say "Finished with $CONFLICTS conflict(s): existing files with the same names were kept. Rename or remove them yourself, then re-run."
fi
if (( ${#PACKS[@]} && !CONFLICTS )); then
  run python3 "$REPO/bin/rh" --project "$PROJECT" init
  for name in "${PACKS[@]}"; do
    run python3 "$REPO/bin/rh" --project "$PROJECT" pack apply "$name"
  done
fi
say "Next: rh doctor            (offline checks)"
say "      rh doctor --live     (one real read-only call per model tier)"
[ "$SCOPE" = project ] && say "      cd $PROJECT && rh init   (initialise or adopt this project)"
[ "$CONFLICTS" -gt 0 ] && exit 1
exit 0
