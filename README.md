# BotSec Downloads — apps.botsec.dev (static)

Static version of the [apps.botsec.dev](https://apps.botsec.dev/) download
catalog for Aozora Kenzu's (AKZ Team) portable Windows apps, built for
GitHub Pages. It replaces the PHP site (`index.php` + `sync.php`) with a
build-time generator: visitors receive finished HTML, and versions stay
fresh through a daily GitHub Actions run.

## How it works

- `apps.json` — the fallback catalog: 25 apps with name, repository, tag,
  version, language, icon, description, and download files. Extracted
  faithfully from the live PHP site's `$apps` array on 2026-12-23.
- `generate.py` — Python 3 standard library only, no dependencies. For
  every app it queries `GET /repos/aozora-kenzu/<repo>/releases/latest`
  on the GitHub API and refreshes tag, version, download links, and sizes.
  Only `zip`/`exe`/`msi`/`7z` assets are listed (checksum/signature files
  are filtered out), labels follow the old `sync.php` conventions
  (`Portable ZIP`, `Portable EXE`, `Installer EXE`, ...), and sizes are
  MiB with one decimal. If the API is unreachable or a release has no
  downloadable assets, the fallback values from `apps.json` are kept.
  Set `GITHUB_TOKEN` in the environment to raise the API rate limit; the
  generator also works without a token.
- `static/` — stylesheet, logo, favicon, IoskeleyMono fonts, and the real
  per-app icons copied from the live site (24 of 25 apps; BotSec TempMail
  keeps its generic mail icon because its repository has no app icon).
- Output goes to `dist/`: `index.html` (cards, hero, search filter,
  JSON-LD `ItemList` generated from the same catalog data), `robots.txt`,
  `sitemap.xml`, `CNAME`, plus the static assets.

## Build locally

```sh
python3 generate.py            # refresh from GitHub API, render dist/
python3 generate.py --offline  # render fallback data only, no API calls
python3 generate.py --staging  # staging build: no CNAME (see below)
```

All local asset paths in the output are relative (`style.css`,
`icons/...`, `logo.png`, `favicon.ico`, `fonts/...`), so the generated
site renders correctly both at the domain root and under a subpath such
as `aozora-kenzu.github.io/BotSec-Downloads/`. Canonical and Open Graph
URLs always point at `https://apps.botsec.dev/`, which is the correct
SEO practice while staging.

## Staging on the github.io subdomain (current plan)

Before any DNS change, the site is tested on the GitHub Pages
subdomain. The `repo-staging/` layout in this package is ready to push
as the repository root: the generated staging output (`index.html`,
`style.css`, `icons/`, `fonts/`, `logo.png`, `favicon.ico`,
`robots.txt`, `sitemap.xml`) sits next to the sources (`apps.json`,
`generate.py`, README, CHANGELOG, LICENSE, `.gitignore`,
`.github/workflows/pages.yml`).

1. Create the repository (planned name: `BotSec-Downloads`, public —
   GitHub Pages from a private repository needs a paid plan) and push
   the contents of `repo-staging/` to `main`.
2. Repository **Settings → Pages → Build and deployment → Source:
   Deploy from a branch**, branch `main`, folder `/ (root)`.
3. Open the test URL:
   <https://aozora-kenzu.github.io/BotSec-Downloads/>
4. There is deliberately **no `CNAME` file** in the staging build
   (`generate.py --staging` skips it). A `CNAME` would make github.io
   redirect to `apps.botsec.dev`, whose DNS still points at the VPS.
   The `CNAME` is only added at DNS cutover time, when the production
   build (default mode, or the Actions workflow) takes over.

The Actions workflow in `.github/workflows/pages.yml` is for production
later: while Pages still deploys from the branch, its deploy job would
fail, so either paste the workflow only at cutover time or expect that
one failing job during staging. It also builds in production mode
(with `CNAME`), which is exactly what cutover needs.

While staging, the generated files at the repository root are committed
on purpose so Pages can serve them directly from the branch; the
`.gitignore` in `repo-staging/` therefore does not exclude them. To
refresh staging content, re-run `python3 generate.py --staging` and
copy `dist/` over the repository root again.

## Deploy (GitHub Pages)

`.github/workflows/pages.yml` builds and deploys on every push to
`main`, on manual `workflow_dispatch`, and daily at 01:00 UTC
(09:00 WITA) so new app releases appear without a manual run. It uses
`actions/upload-pages-artifact` and `actions/deploy-pages` with
`pages: write` and `id-token: write` permissions.

> **Note:** this workflow file must be pasted in through the GitHub web
> UI. The GitHub App used by Mica cannot push files under
> `.github/workflows/`, so everything else can be pushed by the agent
> and this one file added by hand afterwards.

Repository settings needed once: **Settings → Pages → Build and
deployment → Source: GitHub Actions**, and the custom domain
`apps.botsec.dev` (the `CNAME` file in the build output already carries
it).

## DNS cutover (owner's decision, not done yet)

Nothing here changes DNS. When the owner decides to cut over:

1. Push this package to the chosen repository and add the workflow file
   via the web UI.
2. Enable GitHub Pages with the GitHub Actions source and confirm the
   `*.github.io` preview renders correctly.
3. In Cloudflare, point the `apps` record of `botsec.dev` at GitHub
   Pages: a `CNAME` from `apps` to `aozora-kenzu.github.io`
   (DNS only, proxy off, so GitHub can issue the HTTPS certificate).
   Only that one record changes; every other record stays untouched.
4. In the repository's Pages settings, set the custom domain to
   `apps.botsec.dev` and enable **Enforce HTTPS** once the certificate
   is issued.
5. Verify `https://apps.botsec.dev/`, `/robots.txt`, and
   `/sitemap.xml`, then retire the PHP copy on the VPS when satisfied.
   The Google Search Console domain property for `botsec.dev` keeps
   covering the subdomain; the sitemap URL does not change.

Rollback is equally simple: point the `apps` record back at the VPS
while the PHP site still exists there.

## Adding or removing an app

Edit `apps.json` (keep the same keys), drop the app's real repository
icon into `static/icons/`, and push. The daily workflow picks up new
releases on its own; only new or removed catalog entries need a commit.

## License

MIT — see [LICENSE](LICENSE).
