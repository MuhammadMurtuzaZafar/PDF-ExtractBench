# Security

## Uploaded files

- The upload stops as soon as it passes `MAX_FILE_SIZE_MB`. The content must be a PDF, whatever its name says.
- PDFs are inspected in a separate process with time and memory limits. Corrupt and password-protected files are refused.
- Files are stored under random names, never under the user's file name.
- **Scripts and attachments in a PDF are never run.** The libraries only read content, and the browser draws pages with PDF.js.
- Extracted Markdown is shown without raw HTML or remote images, and downloads are sent so that a browser does not run them.

## Who can see what

PDFs are not listed anywhere and have no public folder. A result page is reachable by its address, which contains a long random id, so **anyone who has the address can open it**. The site says so. Only the uploader's browser holds the token that deletes the files.

Files are deleted after `RETENTION_HOURS`. Measurements stay, without the file name or metadata. Visitor addresses are stored only as a keyed hash, for the limits, and removed with the files.

## Model processes

Each model runs in its own process, as a user without privileges, with limits on time, output size and optionally memory. It does not receive database or storage passwords. With `docker-compose.yml` the worker has no route to the internet.

**This is not a full sandbox.** All models of a worker share one container and one user. A PDF that exploits a flaw in a parser could interfere with other work in that container. If you accept files from strangers:

- Give the worker its own machine, with nothing else on it.
- Consider a stronger container runtime such as gVisor.
- Update the images often.

## Abuse

Uploads and runs are limited per visitor and hour, active runs per visitor, and queued runs in total. The hourly counts depend on a correct `TRUSTED_PROXY_HOPS`. Add your proxy's or CDN's own rate limits on a public server.

## Report a problem

Use a private security advisory on GitHub, not a public issue.
