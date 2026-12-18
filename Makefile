# Pinecrest, the payer in the sample request
FIRM ?= 3f1c9a2e-7b4d-4c1e-9a55-2d8e6f0b7c41

.PHONY: up down test lint token sample balances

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
	curl -i --fail-with-body http://localhost:8080/bulk-payments \
		-H "Authorization: Bearer $$($(MAKE) -s token)" \
		-H "Idempotency-Key: $$(openssl rand -hex 16)" \
		-H "Content-Type: application/json" \
		-d @examples/sample_request.json

balances:
	@docker compose exec -T db psql -U payments -c "SELECT id, name, balance_cents FROM firms ORDER BY id"

.env:
	(umask 077; printf "JWT_SECRET=%s\nDB_PASSWORD=%s\n" $$(openssl rand -hex 32) $$(openssl rand -hex 32) > .env)
