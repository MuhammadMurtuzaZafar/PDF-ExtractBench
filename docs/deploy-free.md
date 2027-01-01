# Run it for free

Vercel can host the frontend, but not the models: they need several GB of packages and memory, and a worker that stays on. The backend and worker therefore need a machine of their own. Limits below were checked on 1 January 2027 and change often. This setup has not been tried on these services yet.

| Part | Free option | Limits |
| --- | --- | --- |
| Frontend | Vercel Hobby | For personal, non-commercial use |
| Backend and worker | [Oracle Cloud Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), Arm server | 2 cores, 12 GB RAM, 200 GB disk in total |
| Backend and worker | Your own computer and a tunnel | Works only while the computer is on |

Hugging Face Spaces is no longer free for this: creating a Docker Space [needs a paid plan](https://huggingface.co/docs/hub/spaces-overview).

## Oracle Cloud

1. Create an Ubuntu server with the shape `VM.Standard.A1.Flex`, 2 OCPUs, 12 GB RAM and a 100 GB boot disk. Sign-up asks for a payment card. "Out of host capacity" means there is no free server at the moment, so try again later.
2. Open ports 80 and 443, both in the Oracle network rules and in the server's own firewall. Keep port 8000 closed.
3. Install Docker, clone the repository and follow [deploy-worker.md](deploy-worker.md), with a free hostname from a service such as DuckDNS for HTTPS.
4. Start with the default models. Add Docling or image descriptions once those work. Two Arm cores are slower than the machine in [models.md](models.md).
5. Deploy the frontend as in [deploy-vercel.md](deploy-vercel.md).

Every Python package the models need is published for Arm. Oracle can take back a server that stays idle for 7 days.

## Your own computer

Start the backend as in [deploy-worker.md](deploy-worker.md), then give port 8000 a public HTTPS address with a tunnel, such as Cloudflare Tunnel. Use that address as `NEXT_PUBLIC_API_URL` on Vercel. Good for a demo. Visitors' files are processed on your computer, so read [security.md](security.md) first.
