#!/usr/bin/env bash
# End-to-end server-cart flow test against a running API.
#
# Covers the server-side cart (apps/api/apps/graphql/cart.py): guest cart is
# null, add/increment, stock cap, set/remove, guest-bag merge, cross-session
# persistence, and clear.
#
# Assumes:
#   - the API is running at $BASE (default http://127.0.0.1:8000),
#   - a `carttester` account exists (password below),
#   - BOOK1/BOOK2 are real book IDs in the local DB.
# Adjust the credentials and book IDs to match your local data.
set -euo pipefail

# Resolve the repo root from this script's location so the venv python is found.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PY="$REPO_ROOT/venv/bin/python"
[ -x "$PY" ] || PY="python3"

BASE="${BASE:-http://127.0.0.1:8000}"
EMAIL="carttester@example.com"
PASSWORD="testpass12345"
BOOK1="2e16f186-3d0b-4944-a7da-07550bc6a926"
BOOK2="29f05749-ce3d-4c21-854b-1e4091437b27"

JAR=$(mktemp)
csrf=""

get_csrf() {
  csrf=$(curl -s -c "$JAR" -b "$JAR" "$BASE/api/csrf/" | "$PY" -c "import sys,json;print(json.load(sys.stdin)['csrfToken'])")
}

gql() {
  curl -s -c "$JAR" -b "$JAR" -H "Content-Type: application/json" \
    -H "X-CSRFToken: $csrf" \
    -d "$1" "$BASE/graphql/"
}

signin() {
  curl -s -c "$JAR" -b "$JAR" -H "Content-Type: application/json" \
    -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" \
    "$BASE/api/auth/signin/"
}

get_csrf
echo "== 1. Guest cart query (should be null) =="
gql '{"query":"query { cart { id items { id quantity book { id } } } }"}' | "$PY" -m json.tool

echo "== 2. Sign in (REST; rotates the CSRF token) =="
signin | "$PY" -m json.tool
get_csrf

echo "== 3. cartAdd book1 x2 =="
gql "{\"query\":\"mutation { cartAdd(bookId: \\\"$BOOK1\\\", quantity: 2) { cart { id items { id quantity book { id } } } } }\"}" | "$PY" -m json.tool

echo "== 4. cartAdd book1 +3 more (increment to 5) =="
gql "{\"query\":\"mutation { cartAdd(bookId: \\\"$BOOK1\\\", quantity: 3) { cart { items { quantity } } } }\"}" | "$PY" -m json.tool

echo "== 5. cartAdd book1 +30 (should cap at stock) =="
gql "{\"query\":\"mutation { cartAdd(bookId: \\\"$BOOK1\\\", quantity: 30) { cart { items { quantity } } } }\"}" | "$PY" -m json.tool

echo "== 6. cartSetQuantity book2 -> 3 =="
gql "{\"query\":\"mutation { cartSetQuantity(bookId: \\\"$BOOK2\\\", quantity: 3) { cart { items { quantity book { id } } } } }\"}" | "$PY" -m json.tool

echo "== 7. cartSetQuantity book1 -> 0 (removes line) =="
gql "{\"query\":\"mutation { cartSetQuantity(bookId: \\\"$BOOK1\\\", quantity: 0) { cart { items { quantity book { id } } } } }\"}" | "$PY" -m json.tool

echo "== 8. cartMerge with guest-style items (sums with existing) =="
gql "{\"query\":\"mutation { cartMerge(items: [{bookId: \\\"$BOOK1\\\", quantity: 4}]) { cart { items { quantity book { id } } } } }\"}" | "$PY" -m json.tool

echo "== 9. cartRemove book2 =="
gql "{\"query\":\"mutation { cartRemove(bookId: \\\"$BOOK2\\\") { cart { items { quantity book { id } } } } }\"}" | "$PY" -m json.tool

echo "== 10. Sign out, sign back in, fetch cart (persistence) =="
curl -s -c "$JAR" -b "$JAR" -X POST "$BASE/api/auth/signout/" | "$PY" -m json.tool
rm -f "$JAR"
get_csrf
signin > /dev/null
get_csrf
echo "-- cart after re-login (should still hold book1 x4):"
gql '{"query":"query { cart { items { quantity book { id } } } }"}' | "$PY" -m json.tool

echo "== 11. cartClear =="
gql '{"query":"mutation { cartClear { ok } }"}' | "$PY" -m json.tool
gql '{"query":"query { cart { items { id } } }"}' | "$PY" -m json.tool
rm -f "$JAR"
echo "DONE"
