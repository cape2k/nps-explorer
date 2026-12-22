# Deployment

The site is static: `index.html`, `app.js`, `styles.css`, `maplibre.css` and `data/`, plus `manifest.webmanifest` and `icons/` when present. There is no build step.

## GitHub Pages

`.github/workflows/deploy.yml` publishes those files, and only after `python verify.py --skip-browser` passes. It does not wait for the browser tests.

One-time setup: **Settings > Pages > Build and deployment > Source: GitHub Actions**. The published site is public.

It runs on pushes to `main`, after a successful "Refresh visitor info" run, and by hand from the Actions tab.

## Caching and headers

GitHub Pages does not let you set response headers or cache lifetimes. It compresses text files itself. If you need the settings below, use a host that allows them (such as Netlify or Cloudflare Pages) or put a CDN in front.

| Path | Header |
| --- | --- |
| `/index.html`, `/app.js`, `/styles.css`, `/data/*` | `Cache-Control: no-cache` |
| all | `X-Content-Type-Options: nosniff` |
| all | `Referrer-Policy: strict-origin-when-cross-origin` |
| all | `Permissions-Policy: geolocation=(self)` |

File names carry no version, so a long lifetime would leave visitors on old data. The app also requests `data/` files with `cache: "no-cache"`, so a long lifetime there would not stop it checking the server.

A Content-Security-Policy is not listed: the page has an inline data script, so a policy needs testing first.

## Page size

| File | Raw | Gzipped |
| --- | --- | --- |
| `index.html` | 8.2 MB | 2.0 MB |
| `data/parks.json` | 1.0 MB | 0.3 MB |

With compression on, the large `index.html` costs more in parse time and repository diffs than in download size. After deploying, check that the host sends `Content-Encoding: gzip` or `br`.
