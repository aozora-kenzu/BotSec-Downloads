#!/usr/bin/env python3
"""Static site generator for apps.botsec.dev (GitHub Pages).

Reads the fallback catalog in apps.json, refreshes each app's latest
release data from the GitHub API (tag, version, downloadable assets,
sizes), and renders a fully static site into dist/:

    dist/index.html    catalog page with cards + JSON-LD structured data
    dist/robots.txt    crawler rules pointing at the sitemap
    dist/sitemap.xml   sitemap for the catalog and legal pages
    dist/kryonweb/privacy.html, dist/kryonweb/terms.html   KryonWeb legal pages
    dist/CNAME         custom domain for GitHub Pages
    dist/style.css, dist/logo.png, dist/favicon.ico,
    dist/icons/, dist/fonts/   copied from static/

Python standard library only. Set GITHUB_TOKEN in the environment to
raise the GitHub API rate limit (GitHub Actions provides one); the
generator also works without a token. When the API is unreachable or a
release has no downloadable assets, the fallback values from apps.json
are kept for that app, mirroring the old sync.php behaviour.

Usage:
    python3 generate.py [--out DIR] [--offline] [--staging]

All local asset paths in the output are relative, so the generated site
works both at the domain root and under a subpath such as the GitHub
Pages staging URL (aozora-kenzu.github.io/BotSec-Downloads/). Canonical
and Open Graph URLs always point at https://apps.botsec.dev/.

--staging skips writing dist/CNAME so the github.io staging URL does not
redirect to the production domain before DNS cutover. The default
(production) mode writes CNAME containing apps.botsec.dev.
"""

import argparse
import html
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE_URL = "https://apps.botsec.dev/"


def build_description(apps):
    """Bangun meta description otomatis dari katalog agar tidak basi.

    Memakai jumlah aplikasi dan empat nama pertama sesuai urutan tampil
    kartu di apps.json, tanpa menyebut versi.
    """
    names = ", ".join(app["name"] for app in apps[:4])
    return (
        f"{len(apps)} free portable Windows apps by Aozora Kenzu (AKZ Team) "
        f"— {names}, and more. Single-file .exe, no installer."
    )

# Inline SVG icons (stroke style, 24x24), same set as the PHP site.
ICONS = {
    "terminal": '<rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="7 9 10 12 7 15"/><line x1="12" y1="15" x2="17" y2="15"/>',
    "copy": '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><line x1="3" y1="12" x2="21" y2="12"/><path d="M12 3a13.5 13.5 0 0 1 0 18 13.5 13.5 0 0 1 0-18z"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "route": '<circle cx="6" cy="19" r="3"/><circle cx="18" cy="5" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/>',
    "code": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "note": '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="M15 5l4 4"/>',
    "message": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "mail": '<rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="22,6 12,13 2,6"/>',
    "trash": '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    "cloud": '<path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>',
    "server": '<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>',
    "sparkle": '<polygon points="12 2 15 9 22 12 15 15 12 22 9 15 2 12 9 9 12 2"/>',
    "search": '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
    "shuffle": '<polyline points="16 3 21 3 21 8"/><line x1="4" y1="20" x2="21" y2="3"/><polyline points="21 16 21 21 16 21"/><line x1="15" y1="15" x2="21" y2="21"/><line x1="4" y1="4" x2="9" y2="9"/>',
    "git": '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M6 21V9a9 9 0 0 0 9 9"/>',
    "feather": '<path d="M20.24 12.24a6 6 0 0 0-8.49-8.49L5 10.5V19h8.5z"/><line x1="16" y1="8" x2="2" y2="22"/><line x1="17.5" y1="15" x2="9" y2="15"/>',
}

DOWNLOAD_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
    '<polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>'
)

GITHUB_ICON = (
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.11.79-.25.79-.56v-2.17c-3.2.7-3.87-1.36-3.87-1.36-.52-1.33-1.28-1.68-1.28-1.68-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.19 1.76 1.19 1.03 1.75 2.69 1.25 3.34.95.1-.74.4-1.25.72-1.53-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.78 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.42-2.7 5.39-5.26 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.68.8.56A11.52 11.52 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z"/></svg>'
)


def e(text):
    return html.escape(str(text), quote=True)


def app_icon(key):
    inner = ICONS.get(key, ICONS["grid"])
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        + inner
        + "</svg>"
    )


def app_icon_html(app):
    icon_file = app.get("icon_file")
    if icon_file:
        src = icon_file if icon_file.startswith("http") else icon_file.lstrip("/")
        img = (
            '<img class="app-img" src="' + e(src) + '" alt="" loading="lazy" '
            "onerror=\"this.remove();this.parentNode.querySelector('.app-svg-fallback').style.display='grid';\">"
        )
        fallback = (
            '<span class="app-svg-fallback" style="display:none">'
            + app_icon(app["icon"])
            + "</span>"
        )
        return img + fallback
    return app_icon(app["icon"])


def dl_url(owner, repo, tag, filename):
    return (
        "https://github.com/"
        + urllib.parse.quote(owner, safe="")
        + "/"
        + urllib.parse.quote(repo, safe="")
        + "/releases/download/"
        + urllib.parse.quote(tag, safe="")
        + "/"
        + urllib.parse.quote(filename, safe="")
    )


def format_asset_size(num_bytes):
    if num_bytes >= 1048576:
        return f"{num_bytes / 1048576:.1f} MB"
    if num_bytes >= 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes} B"


def is_downloadable_asset(filename):
    if re.search(r"\.(sha256|sha512|sig|asc|yml|yaml|json|blockmap|txt)$", filename, re.I):
        return False
    return bool(re.search(r"\.(zip|exe|msi|7z)$", filename, re.I))


def infer_asset_label(filename, existing_files):
    for ef in existing_files:
        if ef.get("name", "").lower() == filename.lower() and ef.get("label"):
            return ef["label"]
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    ext_matches = [
        ef["label"]
        for ef in existing_files
        if ef.get("name", "").rsplit(".", 1)[-1].lower() == ext and ef.get("label")
    ]
    if len(ext_matches) == 1:
        return ext_matches[0]
    if ext == "zip":
        return "Portable ZIP"
    if ext == "msi":
        return "Installer MSI"
    if ext == "7z":
        return "Portable 7Z"
    if ext == "exe":
        return "Installer EXE" if re.search(r"(setup|install)", filename, re.I) else "Portable EXE"
    return ext.upper() + " File"


def fetch_latest_release(owner, repo, token):
    url = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "apps-botsec-dev-static-generator",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def refresh_app(owner, app, token):
    """Return (status, detail). Mutates app in place on success."""
    try:
        release = fetch_latest_release(owner, app["repo"], token)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return "fallback", f"API error: {exc}"
    tag = release.get("tag_name") or ""
    assets = [
        asset
        for asset in release.get("assets", [])
        if is_downloadable_asset(asset.get("name", ""))
    ]
    if not tag or not assets:
        return "fallback", "no downloadable assets in latest release"
    files = [
        {
            "label": infer_asset_label(asset["name"], app.get("files", [])),
            "name": asset["name"],
            "size": format_asset_size(int(asset.get("size", 0))),
        }
        for asset in assets
    ]
    changed = tag != app["tag"] or files != app.get("files")
    app["tag"] = tag
    app["version"] = tag
    app["files"] = files
    return ("updated" if changed else "unchanged"), tag


def render_json_ld(owner, apps):
    items = []
    for i, app in enumerate(apps):
        items.append(
            {
                "@type": "ListItem",
                "position": i + 1,
                "item": {
                    "@type": "SoftwareApplication",
                    "name": app["name"],
                    "operatingSystem": "Windows",
                    "applicationCategory": "UtilitiesApplication",
                    "description": app["desc"],
                    "url": f"https://github.com/{owner}/{app['repo']}",
                    "downloadUrl": SITE_URL,
                    "offers": {
                        "@type": "Offer",
                        "price": "0",
                        "priceCurrency": "USD",
                    },
                },
            }
        )
    data = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "Portable Windows Apps by AKZ Team",
        "url": SITE_URL,
        "numberOfItems": len(apps),
        "itemListElement": items,
    }
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def render_card(owner, app):
    search_text = (app["name"] + " " + app["desc"] + " " + app["lang"]).lower()
    file_rows = []
    for f in app["files"]:
        href = dl_url(owner, app["repo"], app["tag"], f["name"])
        file_rows.append(
            "          <li>\n"
            f'            <a class="dl" href="{e(href)}">{DOWNLOAD_ICON}Download</a>\n'
            f'            <span class="file-meta"><strong>{e(f["label"])}</strong>'
            f'<span class="file-name">{e(f["name"])}</span></span>\n'
            f'            <span class="size">{e(f["size"])}</span>\n'
            "          </li>"
        )
    repo_url = f"https://github.com/{owner}/" + urllib.parse.quote(app["repo"], safe="")
    return (
        f'      <article class="card" data-search="{e(search_text)}">\n'
        '        <div class="card-top">\n'
        f'          <span class="app-icon icon-{e(app["icon"])}" aria-hidden="true">{app_icon_html(app)}</span>\n'
        '          <div class="card-title">\n'
        f'            <h2>{e(app["name"])}</h2>\n'
        f'            <p class="lang"><span class="dot"></span>{e(app["lang"])} &middot; Windows &middot; Portable</p>\n'
        "          </div>\n"
        f'          <span class="version">{e(app["version"])}</span>\n'
        "        </div>\n"
        f'        <p class="desc">{e(app["desc"])}</p>\n'
        '        <ul class="files">\n'
        + "\n".join(file_rows)
        + "\n        </ul>\n"
        '        <div class="card-foot">\n'
        f'          <a href="{e(repo_url)}" target="_blank" rel="noopener">Repository &#8599;</a>\n'
        f'          <a href="{e(repo_url)}/releases" target="_blank" rel="noopener">All releases &#8599;</a>\n'
        "        </div>\n"
        "      </article>"
    )


def render_index(owner, apps):
    description = build_description(apps)
    count = len(apps)
    noun = "app" if count == 1 else "apps"
    preview = apps[:4]

    rotator_items = []
    for idx, app in enumerate(apps):
        active = " is-active" if idx == 0 else ""
        rotator_items.append(
            f'          <span class="rotator-item{active}">\n'
            f'            <span class="rotator-name">{e(app["name"])}</span>\n'
            f'            <span class="rotator-ver">{e(app["version"])}</span>\n'
            "          </span>"
        )

    term_rows = []
    for app in preview:
        first_size = app["files"][0]["size"] if app.get("files") else ""
        size_html = f' <span class="ok">&#10003; {e(first_size)}</span>' if first_size else ""
        term_rows.append(
            f'          <p><span class="tp">$</span> <span class="tc">fetch</span> '
            f'{e(app["name"])} <span class="tv">{e(app["version"])}</span>{size_html}</p>'
        )

    hero_icons = []
    for app in apps:
        extra = "" if app.get("icon_file") else " icon-" + e(app["icon"])
        hero_icons.append(f'        <li class="hero-icon-item{extra}">{app_icon_html(app)}</li>')

    cards = "\n".join(render_card(owner, app) for app in apps)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Portable Windows Apps — Download | AKZ Team</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE_URL}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="AKZ Team">
<meta property="og:title" content="Portable Windows Apps — Download | AKZ Team">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="{SITE_URL}logo.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Portable Windows Apps — Download | AKZ Team">
<meta name="twitter:description" content="{e(description)}">
<meta name="twitter:image" content="{SITE_URL}logo.png">
<script type="application/ld+json">{render_json_ld(owner, apps)}</script>
<link rel="icon" href="favicon.ico" type="image/x-icon">
<link rel="apple-touch-icon" href="logo.png">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="topbar">
  <div class="rail topbar-inner">
    <a class="brand" href="./">
      <img class="brand-logo" src="logo.png" alt="AKZ TEAM" width="32" height="33">
      <span class="brand-text">
        <span class="brand-name">Apps Download</span>
        <span class="brand-sub">by AKZ Team</span>
      </span>
    </a>
    <nav class="topnav" aria-label="Primary">
      <a href="#apps">Apps</a>
      <a href="#note">Releases</a>
      <a class="nav-github" href="https://github.com/{owner}" target="_blank" rel="noopener">
        {GITHUB_ICON}
        <span>GitHub</span>
      </a>
    </nav>
  </div>
</header>

<main class="rail">
  <section class="hero rail-section">
    <div class="hero-copy">
      <div class="hero-brand-row">
        <img class="hero-logo" src="logo.png" alt="AKZ TEAM logo" width="64" height="65">
        <p class="eyebrow"><span class="eyebrow-dot"></span>github.com/{owner}</p>
      </div>
      <h1>Portable Windows<br><span class="accent">apps, ready to run.</span></h1>
      <div class="hero-rotator" aria-label="Featured apps">
        <span class="rotator-prefix" aria-hidden="true">&gt;</span>
        <span class="rotator-viewport" id="app-rotator" aria-live="polite">
{chr(10).join(rotator_items)}
        </span>
      </div>
      <p class="lede">Free portable utilities from {owner}'s public GitHub repositories. Download an archive or single binary and launch right away — no installer bloat.</p>
      <div class="hero-actions">
        <a class="btn-primary" href="#apps">Browse {count} Apps &darr;</a>
        <a class="btn-ghost" href="https://github.com/{owner}" target="_blank" rel="noopener">GitHub Profile &#8599;</a>
      </div>
    </div>

    <div class="hero-visual" aria-hidden="true">
      <div class="term">
        <div class="term-head">
          <div class="term-dots">
            <span class="term-dot dot-r"></span><span class="term-dot dot-y"></span><span class="term-dot dot-g"></span>
          </div>
          <span class="term-title">powershell &mdash; releases</span>
          <span class="term-badge">x64</span>
        </div>
        <div class="term-body">
{chr(10).join(term_rows)}
          <p class="term-summary"><span class="ok">&#10003; {count} {noun} &middot; 0 installs</span></p>
          <p><span class="tp">$</span> <span class="cursor"></span></p>
        </div>
      </div>

      <ul class="hero-icons">
{chr(10).join(hero_icons)}
      </ul>
      <p class="hero-visual-cap">{count} {noun} &middot; Win10/11 x64 &middot; portable</p>
    </div>
  </section>

  <section class="toolbar rail-section" aria-label="Filter and summary">
    <ul class="stats-bar" aria-label="Summary">
      <li><strong>{count}</strong><span>{'App' if count == 1 else 'Apps'}</span></li>
      <li><strong>100%</strong><span>Portable</span></li>
      <li><strong>x64</strong><span>Windows 10/11</span></li>
    </ul>
    <div class="search-row">
      <span class="search-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg></span>
      <input id="search" type="search" placeholder="Filter apps by name, stack, or keyword…" value="" autocomplete="off" aria-label="Search apps">
      <kbd class="kbd" aria-hidden="true">/</kbd>
      <span id="count" class="count">{count} {noun}</span>
    </div>
  </section>

  <section id="apps" class="grid-section rail-section">
    <div class="grid">
{cards}
    </div>
    <p id="empty" class="empty" hidden>No apps match your filter. Press <kbd class="kbd">Esc</kbd> or clear the search box to show all {count} apps.</p>
  </section>

  <section id="note" class="note rail-section">
    <span class="note-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg></span>
    <div>
      <h2>Release Hosting Note</h2>
      <p>All binaries and archives are hosted directly on <a href="https://github.com/{owner}" target="_blank" rel="noopener">GitHub Releases</a> — this site only indexes their download links. Versions shown reflect the latest releases synced at build time; check each app's <em>All releases</em> link for pre-releases or older builds. All listed apps target 64-bit Windows 10/11.</p>
    </div>
  </section>
</main>

<footer class="site-footer">
  <div class="rail foot-inner">
    <span class="foot-brand">
      <img class="foot-logo" src="logo.png" alt="AKZ TEAM" width="26" height="27">
      <span class="brand-text">
        <span class="brand-name">Apps Download</span>
        <span class="brand-sub">by AKZ Team</span>
      </span>
    </span>
    <span class="foot-meta">Static build &middot; IoskeleyMono</span>
    <a href="https://github.com/{owner}" target="_blank" rel="noopener">github.com/{owner} &#8599;</a>
  </div>
</footer>

<script>
(function () {{
  var input = document.getElementById('search');
  var cards = Array.prototype.slice.call(document.querySelectorAll('.card'));
  var count = document.getElementById('count');
  var empty = document.getElementById('empty');

  function filter() {{
    var q = input.value.trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (c) {{
      var hit = !q || c.getAttribute('data-search').indexOf(q) !== -1;
      c.style.display = hit ? '' : 'none';
      if (hit) shown++;
    }});
    count.textContent = shown + (shown === 1 ? ' app' : ' apps');
    empty.hidden = shown !== 0;
  }}

  input.addEventListener('input', filter);

  document.addEventListener('keydown', function (ev) {{
    if (ev.key === '/' && document.activeElement !== input && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {{
      var tag = document.activeElement ? document.activeElement.tagName : '';
      if (tag !== 'INPUT' && tag !== 'TEXTAREA') {{
        ev.preventDefault();
        input.focus();
        input.select();
      }}
    }} else if (ev.key === 'Escape' && document.activeElement === input && input.value) {{
      input.value = '';
      filter();
    }}
  }});

  if (input.value) filter();

  var rotatorWrap = document.querySelector('.hero-rotator');
  var rotatorItems = Array.prototype.slice.call(document.querySelectorAll('#app-rotator .rotator-item'));
  if (rotatorItems.length > 1) {{
    var current = 0;
    var timer = null;
    function step() {{
      var prev = rotatorItems[current];
      current = (current + 1) % rotatorItems.length;
      var next = rotatorItems[current];
      prev.classList.remove('is-active');
      prev.classList.add('is-leaving');
      next.classList.remove('is-leaving');
      next.classList.add('is-active');
      setTimeout(function () {{
        prev.classList.remove('is-leaving');
      }}, 380);
    }}
    function start() {{
      if (!timer) timer = setInterval(step, 2400);
    }}
    function stop() {{
      if (timer) {{
        clearInterval(timer);
        timer = null;
      }}
    }}
    if (rotatorWrap) {{
      rotatorWrap.addEventListener('mouseenter', stop);
      rotatorWrap.addEventListener('mouseleave', start);
    }}
    start();
  }}
}})();
</script>
</body>
</html>
"""


ROBOTS_TXT = "User-agent: *\nAllow: /\n\nSitemap: https://apps.botsec.dev/sitemap.xml\n"

SITEMAP_XML = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://apps.botsec.dev/</loc>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
  <url>
    <loc>https://apps.botsec.dev/kryonweb/privacy</loc>
    <changefreq>monthly</changefreq>
    <priority>0.5</priority>
  </url>
  <url>
    <loc>https://apps.botsec.dev/kryonweb/terms</loc>
    <changefreq>monthly</changefreq>
    <priority>0.5</priority>
  </url>
</urlset>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "dist"), help="output directory (default: dist/)")
    parser.add_argument("--offline", action="store_true", help="skip the GitHub API and render fallback data only")
    parser.add_argument("--staging", action="store_true", help="staging build for the github.io subpath: do not write CNAME")
    args = parser.parse_args(argv)

    catalog = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
    owner = catalog.get("owner", "aozora-kenzu")
    apps = catalog["apps"]

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    summary = {"updated": 0, "unchanged": 0, "fallback": 0}
    if args.offline:
        print("offline mode: rendering fallback data from apps.json")
    else:
        for app in apps:
            status, detail = refresh_app(owner, app, token)
            summary[status] += 1
            print(f"{status:9s} {app['name']:24s} {app['version']:9s} {detail if status == 'fallback' else ''}".rstrip())

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    static = ROOT / "static"
    for item in static.iterdir():
        if item.is_dir():
            shutil.copytree(item, out / item.name)
        else:
            shutil.copy2(item, out / item.name)

    (out / "index.html").write_text(render_index(owner, apps), encoding="utf-8")
    (out / "robots.txt").write_text(ROBOTS_TXT, encoding="utf-8")
    (out / "sitemap.xml").write_text(SITEMAP_XML, encoding="utf-8")
    if args.staging:
        print("staging mode: CNAME not written (github.io subpath preview)")
    else:
        (out / "CNAME").write_text("apps.botsec.dev\n", encoding="utf-8")

    print(
        f"built {len(apps)} apps -> {out} "
        f"(updated {summary['updated']}, unchanged {summary['unchanged']}, fallback {summary['fallback']})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
