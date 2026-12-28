: "${CLAUDE_JOB_DIR:?definir el directorio temporal}"
export SPKI=$(docker exec oikos-perf-caddy cat /data/caddy/pki/authorities/local/intermediate.crt 2>/dev/null | openssl x509 -pubkey -noout | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64)
