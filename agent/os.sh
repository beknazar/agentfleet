#!/usr/bin/env bash
# Shared OS bits for the machine-side scripts (bootstrap, harden, services).
#
# Sourced, never executed. Detects Darwin vs Linux once, puts Homebrew and
# ~/.local/bin on PATH so a non-interactive ssh (which on macOS is just
# /usr/bin:/bin:/usr/sbin:/sbin) can see anything we install, and finds the
# Tailscale binary the Mac app ships instead of the Linux one.
#
# Keep this file free of `set -e`: callers choose their own error mode.

AF_OS="$(uname -s)"
af_is_darwin() { [ "$AF_OS" = Darwin ]; }
af_is_linux()  { [ "$AF_OS" = Linux ]; }

# Prepend a directory to PATH if it exists and is not already there.
af_path_prepend() {
  [ -d "$1" ] || return 0
  case ":$PATH:" in *":$1:"*) return 0 ;; esac
  PATH="$1:$PATH"
}

# A non-interactive ssh on macOS does not read .zshrc and does not inherit the
# GUI session's PATH, so brew, nvm-installed node and anything we put in
# ~/.local/bin are invisible until we say so. Harmless on Linux.
af_setup_path() {
  af_path_prepend "$HOME/.local/bin"
  if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [ -x /usr/local/bin/brew ]; then
    eval "$(/usr/local/bin/brew shellenv)"
  fi
  export PATH
}

# Print the tailscale binary, or return 1. The Mac app does not put `tailscale`
# on PATH for ssh sessions; the Linux package does.
af_tailscale_bin() {
  if command -v tailscale >/dev/null 2>&1; then command -v tailscale; return 0; fi
  if [ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]; then
    printf '%s\n' /Applications/Tailscale.app/Contents/MacOS/Tailscale
    return 0
  fi
  return 1
}

# The machine's tailnet IPv4, or empty. Used to bind ttyd/noVNC to an address
# that is not the public IP. `ip -4 -o addr show tailscale0` is Linux-only;
# Tailscale on macOS uses a utun interface with a name that moves.
af_tailnet_ipv4() {
  local ts
  ts="$(af_tailscale_bin)" || return 1
  "$ts" ip -4 2>/dev/null | awk 'NF{print; exit}'
}

# Idempotent PATH drop-in for login AND non-interactive zsh/bash. /etc/profile.d
# does not exist on macOS and would need sudo; the per-user files reach the
# shells tmux actually spawns.
af_write_user_path() {
  local snippet rc
  snippet="$HOME/.agentfleet/path.sh"
  mkdir -p "$HOME/.agentfleet" "$HOME/.local/bin"
  cat >"$snippet" <<'EOF'
# Managed by agentfleet. Makes ~/.local/bin and Homebrew visible to tmux,
# launchd and `ssh host <cmd>`, none of which read a login profile.
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) PATH="$HOME/.local/bin:$PATH" ;; esac
if [ -x /opt/homebrew/bin/brew ]; then
  eval "$(/opt/homebrew/bin/brew shellenv)"
elif [ -x /usr/local/bin/brew ]; then
  eval "$(/usr/local/bin/brew shellenv)"
fi
export PATH
EOF
  for rc in "$HOME/.zshenv" "$HOME/.bashrc"; do
    if ! grep -q 'agentfleet/path.sh' "$rc" 2>/dev/null; then
      printf '\n[ -f %s ] && . %s\n' "$snippet" "$snippet" >>"$rc"
    fi
  done
}
