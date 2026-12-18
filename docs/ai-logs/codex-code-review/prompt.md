Review the code in this repository. It is a finished take-home service: one firm pays many
firms in one request, all or nothing, with several app instances on one PostgreSQL database.

Read README.md and docs/adr/ for the intended behaviour, then review app/, db/, tests/,
docker-compose.yml, Dockerfile, nginx.conf, Makefile and requirements*.txt.

Look for:
1. Bugs and logic problems: wrong balances, double payment, lost credit, partial batch,
   deadlocks, wrong idempotency behaviour, wrong status codes, unhandled input that gives a 500.
2. Security issues: authentication, authorization, injection, secrets, information leaks,
   denial of service.
3. Tests that do not prove what they claim, and important cases with no test.
4. Places where the README or an ADR says something the code does not do.

Rules:
- Do not change any file.
- For each finding give: severity (critical, high, medium, low), file and line, a concrete
  input or sequence that triggers it, and the smallest fix.
- Say clearly which findings you confirmed and which are only suspected.
- The service is small on purpose. Do not suggest new layers, abstractions or features.
  The trade-offs in docs/adr/ are known; report one only if its reasoning is wrong.
- If an area is sound, say so in one line.
