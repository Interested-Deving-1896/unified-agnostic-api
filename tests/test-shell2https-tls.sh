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
make_cert ipv6 "IP:::1"

export UAA_HOST=127.0.0.1
export UAA_TLS_SERVER_NAME=127.0.0.1
export UAA_TLS_CERT_FILE="$TMP/valid-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/valid-key.pem"
validate_shell2https_tls
echo "valid certificate/key pair: ok"

if (unset UAA_TLS_KEY_FILE; validate_shell2https_tls) >/dev/null 2>&1; then
  echo "missing key unexpectedly accepted" >&2
  exit 1
fi
echo "missing TLS material rejected: ok"

printf 'not a certificate\n' > "$TMP/invalid-cert.pem"
export UAA_TLS_CERT_FILE="$TMP/invalid-cert.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "invalid certificate unexpectedly accepted" >&2
  exit 1
fi
echo "invalid certificate rejected: ok"

ln -s "$TMP/valid-cert.pem" "$TMP/cert-link.pem"
export UAA_TLS_CERT_FILE="$TMP/cert-link.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "symlink certificate unexpectedly accepted" >&2
  exit 1
fi
echo "certificate symlink rejected: ok"

ln -s "$TMP/valid-key.pem" "$TMP/key-link.pem"
export UAA_TLS_CERT_FILE="$TMP/valid-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/key-link.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "symlink private key unexpectedly accepted" >&2
  exit 1
fi
echo "private-key symlink rejected: ok"

export UAA_TLS_KEY_FILE="$TMP/valid-key.pem"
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

# Verify IPv6 SAN matching independently of IPv4/DNS handling.
chmod 600 "$TMP/valid-key.pem"
export UAA_HOST=::1
export UAA_TLS_SERVER_NAME=::1
export UAA_TLS_CERT_FILE="$TMP/ipv6-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/ipv6-key.pem"
validate_shell2https_tls
echo "IPv6 SAN identity accepted: ok"

# The launcher must fail before starting a server when TLS material is absent.
mkdir -p "$TMP/bin"
printf '#!/usr/bin/env bash\nexit 0\n' > "$TMP/bin/shell2http"
chmod 700 "$TMP/bin/shell2http"

if PATH="$TMP/bin:$PATH" UAA_BACKEND=shell2https UAA_TLS_CERT_FILE='' UAA_TLS_KEY_FILE='' \
  bash "$ROOT/server/start.sh" --backend shell2https >/dev/null 2>&1; then
  echo "shell2https unexpectedly started without TLS material" >&2
  exit 1
fi
echo "no plaintext fallback: ok"
