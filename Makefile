# Pinecrest, the payer in the sample request
FIRM ?= 3f1c9a2e-7b4d-4c1e-9a55-2d8e6f0b7c41
LOPEZ = 8b2e4c71-0d3a-4f6e-b1c9-5a7d2e9f4c10

SEND = curl -i http://localhost:8080/bulk-payments \
	-H "Idempotency-Key: $$(openssl rand -hex 16)" \
	-H "Content-Type: application/json"

.PHONY: up down test lint token sample sample-no-funds sample-wrong-firm balances

up: .env
	docker compose up -d --build --wait

# Also deletes the database, so the next "make up" starts from the seed.
down: .env
	docker compose down -v

test: .env
	docker compose run --rm --build tests

lint: .env
	docker compose run --rm --build --no-deps tests sh -c "ruff check --no-cache . && ruff format --no-cache --check ."

token:
	@docker compose exec -T app python -m app.auth $(FIRM)

sample:
	$(SEND) --fail-with-body -H "Authorization: Bearer $$($(MAKE) -s token)" -d @examples/sample_request.json

# Expect 422: Pinecrest can pay the first payment but not both, so nothing is paid.
sample-no-funds:
	$(SEND) -H "Authorization: Bearer $$($(MAKE) -s token)" -d @examples/no_funds_request.json

# Expect 403: Lopez tries to pay with Pinecrest's money.
sample-wrong-firm:
	$(SEND) -H "Authorization: Bearer $$($(MAKE) -s token FIRM=$(LOPEZ))" -d @examples/sample_request.json

balances:
	@docker compose exec -T db psql -U payments -c "SELECT id, name, balance_cents FROM firms ORDER BY id"

.env:
	(umask 077; printf "JWT_SECRET=%s\nDB_PASSWORD=%s\n" $$(openssl rand -hex 32) $$(openssl rand -hex 32) > .env)
