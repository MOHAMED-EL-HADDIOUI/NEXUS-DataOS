# Environment & secrets policy

- Secrets live in process env (or `.env` locally, git-ignored). Never in code,
  fixtures, tests, prompts, logs, or result files.
- Provider keys: `*_API_KEY` read once per call; errors/logs pass through
  `redact()` (tested: key-like strings and exact values never surface).
- REST ingestion takes an env-var *name* (`auth_env`), never the secret value.
- JWT secret: set a long random value in production; demo default is for local only.
- OAuth-style refresh flows: N/A (local users + JWT); DB credential encryption
  lives in `db/vault.py`, decrypted only inside execution services.
- Rotate by restarting with new env; no secret migration needed (all stateless).
