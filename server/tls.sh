#!/usr/bin/env bash
# server/tls.sh — fail-closed TLS material validation for the shell2https profile.

validate_shell2https_tls() {
  local cert_file="${UAA_TLS_CERT_FILE:-}"
  local key_file="${UAA_TLS_KEY_FILE:-}"
  local server_name="${UAA_TLS_SERVER_NAME:-${UAA_HOST:-127.0.0.1}}"
  local key_mode not_before not_after now cert_pub key_pub

  if [[ -z "$cert_file" || -z "$key_file" ]]; then
    error "shell2https requires UAA_TLS_CERT_FILE and UAA_TLS_KEY_FILE; refusing plaintext fallback"
    return 1
  fi
  if [[ -L "$cert_file" || -L "$key_file" || ! -f "$cert_file" || ! -f "$key_file" ]]; then
    error "TLS certificate and key must be existing regular files, not symlinks"
    return 1
  fi
  if [[ ! -r "$cert_file" || ! -r "$key_file" ]]; then
    error "TLS certificate or private key is not readable"
    return 1
  fi

  key_mode="$(stat -c '%a' "$key_file" 2>/dev/null)" || {
    error "unable to inspect private-key permissions"
    return 1
  }
  if (( (8#$key_mode & 077) != 0 )); then
    error "private key permissions are too broad; require owner-only access (for example chmod 600)"
    return 1
  fi

  if ! openssl x509 -in "$cert_file" -noout >/dev/null 2>&1; then
    error "TLS certificate is not a valid X.509 certificate"
    return 1
  fi
  if ! openssl pkey -in "$key_file" -noout >/dev/null 2>&1; then
    error "TLS private key is invalid or encrypted without a supported non-interactive key source"
    return 1
  fi

  not_before="$(openssl x509 -in "$cert_file" -noout -startdate 2>/dev/null | sed 's/^notBefore=//')"
  not_after="$(openssl x509 -in "$cert_file" -noout -enddate 2>/dev/null | sed 's/^notAfter=//')"
  now="$(date -u +%s)"
  not_before="$(date -u -d "$not_before" +%s 2>/dev/null)" || {
    error "unable to parse TLS certificate notBefore date"
    return 1
  }
  not_after="$(date -u -d "$not_after" +%s 2>/dev/null)" || {
    error "unable to parse TLS certificate notAfter date"
    return 1
  }
  if (( now < not_before )); then
    error "TLS certificate is not yet valid"
    return 1
  fi
  if (( now >= not_after )); then
    error "TLS certificate has expired"
    return 1
  fi

  cert_pub="$(openssl x509 -in "$cert_file" -pubkey -noout 2>/dev/null)" || {
    error "unable to read certificate public key"
    return 1
  }
  key_pub="$(openssl pkey -in "$key_file" -pubout 2>/dev/null)" || {
    error "unable to derive private-key public component"
    return 1
  }
  if [[ "$cert_pub" != "$key_pub" ]]; then
    error "TLS certificate and private key do not match"
    return 1
  fi

  # OpenSSL hostname checks may fall back to the legacy Common Name when
  # subjectAltName is absent. Require the SAN extension explicitly so the
  # configured listener identity is always validated against SAN only.
  local san_extension
  san_extension="$(openssl x509 -in "$cert_file" -noout -ext subjectAltName 2>/dev/null)" || {
    error "TLS certificate must contain a subjectAltName extension"
    return 1
  }
  if ! grep -Fq "X509v3 Subject Alternative Name" <<<"$san_extension"; then
    error "TLS certificate must contain a subjectAltName extension"
    return 1
  fi

  if [[ "$server_name" == *:* || "$server_name" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    if ! openssl x509 -in "$cert_file" -noout -checkip "$server_name" >/dev/null 2>&1; then
      error "TLS certificate SAN does not match listener IP $server_name"
      return 1
    fi
  else
    if ! openssl x509 -in "$cert_file" -noout -checkhost "$server_name" >/dev/null 2>&1; then
      error "TLS certificate SAN does not match listener name $server_name"
      return 1
    fi
  fi

  return 0
}
