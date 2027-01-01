# Run it in GitHub Codespaces

A free way to try the project or show it to others, without installing anything. The whole platform runs on a machine from GitHub, and you use it in the browser.

## Start

1. On the repository page, choose **Code**, **Codespaces**, **Create codespace**. The 2-core machine is enough for the default models.
2. Wait for the first setup. It builds the images and downloads Marker, which can take ten minutes or more. Later starts are much quicker.
3. Open the **Ports** tab and click the address of port 3000.

To share it, right-click port 3000 in the **Ports** tab and choose **Port Visibility**, **Public**. Anyone with the address can then upload PDFs and see the leaderboard, so make it private again when you are done. Visitors may first see a GitHub page that asks them to continue.

## Limits

- A personal GitHub account includes [120 core hours and 15 GB of storage a month](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces), checked in January 2027. That is 60 hours on a 2-core machine. Without a payment method, use stops at the limit and nothing is charged.
- The codespace stops after 30 minutes without activity in the editor, even while visitors use the site. You can [raise this to 4 hours](https://docs.github.com/en/codespaces/setting-your-user-preferences/setting-your-timeout-period-for-github-codespaces). Start it again from <https://github.com/codespaces>. The address stays the same.
- A stopped codespace still uses storage. Delete it when you no longer need it.
- All visitors share the upload and benchmark limits, because the site cannot tell them apart here. Raise them in `.env` if needed, then run `docker compose up -d`.

## Problems

```bash
docker compose ps
```

```bash
docker compose logs --tail 50 api worker
```

If the first setup was interrupted, run it again:

```bash
bash .devcontainer/setup.sh && bash .devcontainer/start.sh
```
