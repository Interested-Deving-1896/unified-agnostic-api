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

# A legacy Common-Name-only certificate must not satisfy the SAN contract.
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$TMP/cn-only-key.pem" -out "$TMP/cn-only-cert.pem" \
  -days 2 -subj "/CN=localhost" >/dev/null 2>&1
chmod 600 "$TMP/cn-only-key.pem"


# Generate deterministic validity-window fixtures with a disposable test CA.
mkdir -p "$TMP/newcerts"
: > "$TMP/index.txt"
echo 1000 > "$TMP/serial"
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$TMP/ca-key.pem" -out "$TMP/ca-cert.pem" \
  -days 10 -subj "/CN=UAAPI TLS Test CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" >/dev/null 2>&1
openssl req -new -newkey rsa:2048 -nodes \
  -keyout "$TMP/time-key.pem" -out "$TMP/time.csr" \
  -subj "/CN=localhost" >/dev/null 2>&1
chmod 600 "$TMP/ca-key.pem" "$TMP/time-key.pem"
cat > "$TMP/openssl-ca.cnf" <<EOF
[ ca ]
default_ca = CA_default
[ CA_default ]
database = $TMP/index.txt
new_certs_dir = $TMP/newcerts
certificate = $TMP/ca-cert.pem
private_key = $TMP/ca-key.pem
serial = $TMP/serial
default_md = sha256
policy = policy_any
x509_extensions = server_ext
unique_subject = no
[ policy_any ]
commonName = supplied
[ server_ext ]
subjectAltName = IP:127.0.0.1
basicConstraints = CA:FALSE
keyUsage = digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
EOF
future_start="$(date -u -d '+1 day' +%Y%m%d%H%M%SZ)"
future_end="$(date -u -d '+3 day' +%Y%m%d%H%M%SZ)"
openssl ca -batch -config "$TMP/openssl-ca.cnf" -in "$TMP/time.csr" \
  -out "$TMP/future-cert.pem" -startdate "$future_start" -enddate "$future_end" >/dev/null 2>&1
past_start="$(date -u -d '-3 day' +%Y%m%d%H%M%SZ)"
past_end="$(date -u -d '-1 day' +%Y%m%d%H%M%SZ)"
openssl ca -batch -config "$TMP/openssl-ca.cnf" -in "$TMP/time.csr" \
  -out "$TMP/expired-cert.pem" -startdate "$past_start" -enddate "$past_end" >/dev/null 2>&1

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

export UAA_TLS_KEY_FILE="$TMP/time-key.pem"
export UAA_TLS_CERT_FILE="$TMP/future-cert.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "not-yet-valid certificate unexpectedly accepted" >&2
  exit 1
fi
echo "not-yet-valid certificate rejected: ok"

export UAA_TLS_CERT_FILE="$TMP/expired-cert.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "expired certificate unexpectedly accepted" >&2
  exit 1
fi
echo "expired certificate rejected: ok"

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

# CI runs as an unprivileged account; mode 000 must be rejected as unreadable.
chmod 000 "$TMP/valid-cert.pem"
export UAA_TLS_CERT_FILE="$TMP/valid-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/valid-key.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "unreadable certificate unexpectedly accepted" >&2
  exit 1
fi
chmod 644 "$TMP/valid-cert.pem"
echo "unreadable certificate rejected: ok"

chmod 000 "$TMP/valid-key.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "unreadable private key unexpectedly accepted" >&2
  exit 1
fi
chmod 600 "$TMP/valid-key.pem"
echo "unreadable private key rejected: ok"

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


# CN=localhost must not be accepted when subjectAltName is absent.
export UAA_TLS_SERVER_NAME=localhost
export UAA_TLS_CERT_FILE="$TMP/cn-only-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/cn-only-key.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "CN-only certificate unexpectedly accepted" >&2
  exit 1
fi
echo "CN-only certificate without SAN rejected: ok"

# This fixture has CN=localhost but SAN=DNS:other.invalid; SAN is authoritative.
export UAA_TLS_SERVER_NAME=localhost
export UAA_TLS_CERT_FILE="$TMP/other-cert.pem"
export UAA_TLS_KEY_FILE="$TMP/other-key.pem"
if validate_shell2https_tls >/dev/null 2>&1; then
  echo "certificate with matching CN but mismatched SAN unexpectedly accepted" >&2
  exit 1
fi
echo "mismatched SAN overrides matching CN: ok"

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
