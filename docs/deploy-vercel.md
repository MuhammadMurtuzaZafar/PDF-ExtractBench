# Deploy the frontend to Vercel

Free servers for the backend are listed in [deploy-free.md](deploy-free.md).

Only the frontend runs on Vercel. Models need more time, memory and disk than Vercel Functions offer, so the API and the workers run elsewhere. Set those up first: [deploy-worker.md](deploy-worker.md).

1. In Vercel, import the repository.
2. Set **Root Directory** to `frontend`. The build settings come from `frontend/vercel.json`.
3. Add the environment variable `NEXT_PUBLIC_API_URL` with the public HTTPS address of your API, such as `https://api.example.com`, without a slash at the end. An `http://` address does not work, because browsers block it on an HTTPS page.
4. If you use a fork, set `NEXT_PUBLIC_GITHUB_URL` to it.
5. Deploy.
6. On the API server, allow the new site and restart the API:

   ```bash
   CORS_ORIGINS=https://your-app.vercel.app
   ```

   To also allow preview deployments, set `CORS_ORIGIN_REGEX=https://your-app-.*\.vercel\.app`. Make the pattern specific to your own project and team.

Both `NEXT_PUBLIC_` values are fixed when the site is built. Redeploy after changing them.

## Check it

Open `https://your-app.vercel.app/api/health`. `backend.status` should be `ok` and `workers_online` at least 1.

| Problem | Likely cause |
| --- | --- |
| The page says the server cannot be reached, but `/api/health` is fine | `CORS_ORIGINS` does not match the site's address exactly |
| `backend` is `unreachable` | Wrong `NEXT_PUBLIC_API_URL`, or the API is down |
| `workers_online` is 0 | The worker is not running or cannot reach the database |

Uploads go from the browser straight to the API, so Vercel's request size limit does not apply. If a reverse proxy stands before the API, its limit must be above `MAX_FILE_SIZE_MB`.
