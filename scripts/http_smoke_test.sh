#!/usr/bin/env bash

set -euo pipefail

base_url=${BASE_URL:-http://127.0.0.1:8000}
base_url=${base_url%/}
token=${TOKEN:?Set TOKEN to a writer token: TOKEN=$(python scripts/create_token.py smoke-test writer)}
response_file=$(mktemp)
book_id=""
start_time=$(date +%s)

log() {
    printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

fail() {
    log "FAIL: $*" >&2
    exit 1
}

log_response() {
    local body
    body=$(tr -d '\n' < "$response_file")
    if [[ ${#body} -gt 1000 ]]; then
        body="${body:0:1000}..."
    fi
    [[ -n "$body" ]] && log "response: $body"
}

cleanup() {
    if [[ -n "$book_id" ]]; then
        log "cleanup: deleting test book id=$book_id"
        if ! curl --silent --show-error --output /dev/null \
            --header "Authorization: Bearer $token" \
            --request DELETE "$base_url/books/$book_id"; then
            log "cleanup: failed to delete test book id=$book_id" >&2
        fi
    fi
    rm -f "$response_file"
}
trap cleanup EXIT

request() {
    local expected_status=$1
    local method=$2
    local path=$3
    local data=${4:-}
    local args=(--silent --show-error --output "$response_file" --write-out "%{http_code}"
        --request "$method")

    if [[ ${AUTH:-yes} == yes ]]; then
        args+=(--header "Authorization: Bearer $token")
    fi

    if [[ -n "$data" ]]; then
        args+=(--header "Content-Type: application/json" --data "$data")
    fi

    log "request: $method $base_url$path (expected HTTP $expected_status)"
    [[ -n "$data" ]] && log "request body: $data"

    local status request_start
    request_start=$(date +%s)
    if ! status=$(curl "${args[@]}" "$base_url$path"); then
        fail "$method $path could not connect to $base_url"
    fi
    log "result: HTTP $status in $(($(date +%s) - request_start))s"

    if [[ "$status" != "$expected_status" ]]; then
        log_response
        fail "$method $path expected $expected_status, received $status"
    fi

    log_response
}

log "starting HTTP smoke test against $base_url"

request 200 GET /healthz/
grep -q '"database":"connected"' "$response_file" \
    || fail "/healthz/: database is not connected"

request 200 GET /healthz/ready
AUTH=no request 401 GET "/books?page=1&page_size=20"
request 200 GET "/books?page=1&page_size=20"

marker="smoke-test-$(date +%s)"
request 201 POST /books \
    "{\"title\":\"$marker\",\"author\":\"HTTP smoke test\",\"isbn\":\"9780000000001\",\"published_date\":\"2026-01-01\"}"

book_id=$(sed -n 's/.*"id":[[:space:]]*\([0-9][0-9]*\).*/\1/p' "$response_file")
if [[ -z "$book_id" ]]; then
    fail "POST /books response did not contain a book id"
fi
log "created test book id=$book_id"

request 200 GET "/books/$book_id"
grep -q "\"title\":\"$marker\"" "$response_file" \
    || fail "GET /books/$book_id returned an unexpected title"

request 200 PUT "/books/$book_id" \
    "{\"title\":\"$marker-updated\",\"author\":\"HTTP smoke test\"}"
grep -q "\"title\":\"$marker-updated\"" "$response_file" \
    || fail "PUT /books/$book_id did not apply the update"

request 200 DELETE "/books/$book_id"
book_id=""

log "HTTP smoke test passed in $(($(date +%s) - start_time))s: $base_url"
