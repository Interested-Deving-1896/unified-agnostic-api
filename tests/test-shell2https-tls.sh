#!/usr/bin/env bash
# Offline validation tests for the shell2https TLS profile.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
chmod 700 "$TMP"

# shellcheck source=../lib/log.sh
source "$ROOT/lib/log.sh"
# shellcheck source=../server/tls.sh
source "$ROOT/server/tls.sh"

make_cert() {
  local prefix="$1" san="$2"
  openssl req -x509 -newkey rsa:2048 -nodes \
    -keyout "$TMP/$prefix-key.pem" -out "$TMP/$prefix-cert.pem" \
    -days 2 -subj "/CN=localhost" \
    -addext "subjectAltName=$san" >/dev/null 2>&1
  chmod 600 "$TMP/$prefix-key.pem"
}

make_cert valid "DNS:localhost,IP:127.0.0.1"
make_cert other "DNS:other.invalid"

export UAA_HOST=127.0.0.1
export UAA_TLS_CERT_FILE="$TMP/valid-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/valid-key.pem"
validate_shell2https_tls
echo "valid certificate/key pair: ok"

if (unset UAA_TLS_KEY_FILE; validate_shell2https_tls) >/dev/null 2>&1; then
  echo "missing key unexpectedly accepted" >&2
  exit 1
fi
echo "missing TLS material rejected: ok"

export UAA_TLS_CERT_FILE="$TMP/other-cert.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "certificate with wrong SAN unexpectedly accepted" >&2
  exit 1
fi
echo "listener identity mismatch rejected: ok"

export UAA_TLS_CERT_FILE="$TMP/valid-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/other-key.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "mismatched key unexpectedly accepted" >&2
  exit 1
fi
echo "mismatched key rejected: ok"

chmod 644 "$TMP/valid-key.pem"
export UAA_TLS_KEY_FILE="$TMP/valid-key.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "over-permissive private key unexpectedly accepted" >&2
  exit 1
fi
echo "private-key permissions enforced: ok"

# The launcher must fail before starting a server when TLS material is absent.
mkdir -p "$TMP/bin"
printf '#!/usr/bin/env bash\\nexit 0\\n' > "$TMP/bin/shell2http"
chmod 700 "$TMP/bin/shell2http"

# The stub ensures the launcher reaches the TLS guard without starting a server.
if PATH="$TMP/bin:$PATH" UAA_BACKEND=shell2https UAA_TLS_CERT_FILE='' UAA_TLS_KEY_FILE='' \
  bash "$ROOT/server/start.sh" --backend shell2https >/dev/null 2>&1; then
  echo "shell2https unexpectedly started without TLS material" >&2
  exit 1
fi
echo "no plaintext fallback: ok"
