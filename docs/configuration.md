# Configuration

All settings are environment variables. [.env.example](../.env.example) lists them with their defaults, and `backend/app/config.py` defines them. After a change, run `docker compose up -d`. Changes to `NEXT_PUBLIC_API_URL` or `MODEL_ENVS` need `--build`.

## Private setup

The defaults suit one computer. You may want higher limits:

```bash
MAX_PAGES=200
MAX_FILE_SIZE_MB=200
MODEL_TIMEOUT_SECONDS=3600
RETENTION_HOURS=720
UPLOAD_RATE_PER_HOUR=10000
RUN_RATE_PER_HOUR=10000
```

There are no user accounts. Anyone who can reach the API can use it, so keep a private server on a private network or behind a login at your reverse proxy.

## Public setup

- Set `POSTGRES_PASSWORD` and `CLIENT_HASH_SECRET` to long random values.
- Put the API behind HTTPS and set `TRUSTED_PROXY_HOPS` to the number of proxies in front of it.
- Set `CORS_ORIGINS` to the address of your frontend.
- Set `MODEL_MAX_RAM_MB` below the worker's memory, so a large model is stopped before the machine runs out.
- Keep `MAX_PAGES` low, and use `ENABLED_MODELS` to leave out models that are too slow for your hardware or whose licence does not fit.

## More workers

Each worker runs one benchmark at a time. For more capacity, start a worker on another machine with a different `WORKER_NAME`. Two workers on one machine compete with each other and make the measurements unreliable.
