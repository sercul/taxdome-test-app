# 0007. Docker Compose, three replicas behind nginx

Status: accepted, 2026-12-18

## Context

The brief says to assume several load-balanced instances and to "pretend" there is a
relational database. Reviewers must be able to run the service with little effort.

## Decision

One `docker-compose.yml`:

- `db`: real PostgreSQL 17. It loads `schema.sql` and `seed.sql` on first start.
  Its port is not published to the host.
- `app`: the service, three replicas, one process each. The containers hold no state.
- `lb`: nginx on host port 8080, sending requests to the replicas in turn.
- `tests`: runs pytest against a separate `payments_test` database.

The image runs as a non-root user.

## Why

- A real database is the only way to prove the locking works.
- Three replicas show the brief's setup directly: requests really do land on different
  processes that share nothing but the database.
- Replicas need one address in front of them. Three containers cannot all take host port
  8080, so something has to spread the requests. That is all nginx does here: about 15
  lines of config, and no application code depends on it. Any other load balancer would do.
- Loading the schema from SQL files means no migration step and no extra container, and
  it only happens once, so a restart never touches balances.

## Cost

- Changing `schema.sql` needs a fresh volume (`docker compose down -v`).
- nginx reads the replica addresses once at start. Scaling up later needs an nginx restart.
