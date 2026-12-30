# Changelog

## [Unreleased]

### Added
- KryonWeb Privacy Policy (`static/kryonweb/privacy.html`) and Terms of Service
  (`static/kryonweb/terms.html`), under a per-app `kryonweb/` section pages for the Google OAuth consent screen,
  included in the sitemap.
- CheckUS card (26 apps total) with its real repository icon loaded
  from the CheckUS repo; `generate.py` now accepts absolute icon URLs.
- VSocks card (27 apps total) with its real repository icon.
- AuthZ card (28 apps total) with its real repository icon.
- KryonWeb card (29 apps total) with its real repository logo; portable
  ZIP, single EXE and installer EXE from the v1.0.3 release.

### Changed
- Meta description (and Open Graph/Twitter descriptions) is now built
  automatically from `apps.json` — app count plus the first four app
  names — instead of a hand-written constant, so it can no longer go
  stale when apps are added or removed.

### Added
- Static GitHub Pages version of the apps.botsec.dev download catalog,
  prepared locally on 2026-12-23 from the live PHP site on plus-two.
- `apps.json` fallback catalog with all 25 apps, extracted faithfully
  from the live `index.php` `$apps` array (order, names, repositories,
  tags, versions, languages, icons, descriptions, download files).
- `generate.py` (Python 3 standard library only): refreshes each app
  from the GitHub Releases API at build time with the same asset filter
  (zip/exe/msi/7z), label conventions, and MiB size format as the old
  `sync.php`; keeps fallback data when the API fails; renders
  `index.html` with the same layout, cards, and SEO (title, meta,
  canonical, Open Graph/Twitter, JSON-LD ItemList), plus `robots.txt`,
  `sitemap.xml`, and `CNAME`.
- Real per-app icons, logo, favicon, stylesheet, and IoskeleyMono fonts
  copied from the live site (24 of 25 icons; BotSec TempMail generic).
- GitHub Actions workflow (`.github/workflows/pages.yml`) that builds
  and deploys to GitHub Pages on push, manual dispatch, and a daily
  schedule. To be pasted via the GitHub web UI after the first push.
- Staging mode (`generate.py --staging`): all local asset paths are now
  relative so the site works under the
  `aozora-kenzu.github.io/BotSec-Downloads/` subpath, and the staging
  build writes no `CNAME` so github.io does not redirect to the
  production domain before DNS cutover. Canonical/Open Graph URLs keep
  pointing at `https://apps.botsec.dev/`.
- `repo-staging/` layout: generated staging output at the repository
  root next to the sources, ready to push and serve via GitHub Pages
  "Deploy from a branch" for testing before the domain move.
