# Deploy the backend and workers

## Everything on one server

```bash
cp .env.example .env    # then edit it
docker compose up --build -d
```

This starts PostgreSQL, Redis, the API, one worker and the frontend. Database migrations run when the API starts. If the frontend is on Vercel, leave it out here:

```bash
docker compose up --build -d api worker
```

Put a reverse proxy with HTTPS before port 8000. A complete Caddy configuration:

```
api.example.com {
    reverse_proxy localhost:8000
}
```

Then set `TRUSTED_PROXY_HOPS=1`, and block port 8000 from the internet, or visitors can skip the proxy and its headers.

## NVIDIA GPU

Install the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html), then add the GPU file to every Compose command:

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d
```

PaddleOCR needs a different package for GPUs. In `model-workers/requirements/paddle.txt`, replace the `paddlepaddle` line with the `paddlepaddle-gpu` build that fits your CUDA version, following PaddlePaddle's installation page.

## A worker on another machine

Use this for a rented GPU server. The worker must reach the same PostgreSQL, Redis and storage as the API, so:

- Use a managed PostgreSQL and Redis, or reach yours over a private network or VPN. Never open Redis to the internet.
- Set `STORAGE_BACKEND=s3` for the API and the worker. Any S3-compatible service works. Keep the bucket private.
- Set the same `DATABASE_URL` and `REDIS_URL` in `.env` on both machines.

On the worker machine, fill `.env` with `DATABASE_URL`, `REDIS_URL`, the `S3_*` values and a unique `WORKER_NAME`, then:

```bash
docker compose -f docker-compose.worker.yml up --build -d
```

The API picks a worker that has all the selected models. Nothing needs to be registered.

This setup does not cut the worker off from the internet, unlike the single-server one. Restrict outgoing traffic with a firewall to the database, Redis and storage.

## Add models

See [models.md](models.md).

## Health and logs

- `GET /api/v1/health` returns 503 when the database, storage or queue fails.
- The API and the worker log JSON lines: `docker compose logs -f api worker`.
- A worker that restarts marks the benchmark it left behind as failed. If it does not come back, the API does so after about three minutes.

## Update

```bash
git pull
docker compose up --build -d
```

Back up the `postgres` volume to keep the measurements. Uploaded files are temporary.
