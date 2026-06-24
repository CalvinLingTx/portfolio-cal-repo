# portfolio-cal-repo-Repo

A JSON-driven, statically-generated single-page portfolio template. Content lives in `content/*.json`, a Python script renders it through Jinja2 templates to plain HTML, and the resulting `dist/` is deployed to Cloudflare Pages from GitHub Actions. Media is expected to live on a CDN (e.g. a public Cloudflare R2 bucket); the JSON references it by absolute URL.

(Author's note: Recommend using uv as it is much quicker to handle dependency resolution and installation than pip)


## How to use this template?

```bash
git clone https://github.com/<you>/portfolio-cal-repo.git
cd portfolio-cal-repo-repo

uv sync                                  # installs jinja2 + html5validator
uv run python scripts/generate.py        # renders content/home.example.json as a demo
python -m http.server 8000 -d dist       # preview at http://localhost:8000
```


Out of the box the generator falls back to `content/home.example.json`, so a fresh clone produces a previewable page with placeholder data. When you are ready to put in your own content:


```bash
cp content/home.example.json content/home.json
# Edit content/home.json with your details and rebuild.
uv run python scripts/generate.py
```

`content/home.json` is gitignored by default (see [.gitignore](.gitignore)) so your personal content does not get committed to the public template.

## Commands

| Command                                              | Description                                              |
| ---------------------------------------------------- | -------------------------------------------------------- |
| `uv run python scripts/generate.py`                  | Render every page in `content/` to `dist/`               |
| `uv run python scripts/generate.py all`              | Same as above                                            |
| `uv run python scripts/generate.py home`             | Render only the `home` page                              |
| `uv run python scripts/generate.py --list`           | List discoverable pages                                  |
| `uv run python scripts/generate.py --check`          | Validate JSON schema without writing `dist/`             |
| `uv run html5validator --root dist --also-check-css` | Lint generated HTML (requires Java; CI has it)           |

## Project layout

```
portfolio-cal-repo/
  content/
    home.example.json      # template content shipped with the repo
    home.json              # your real content (gitignored, you create it)
  templates/
    base.html.j2           # <head>, meta tags, Pico link, JSON-LD, theme toggle
    home.html.j2           # composes the partials below
    partials/
      about.html.j2
      experience.html.j2
      education.html.j2
      projects.html.j2
      project_links.html.j2
      socials.html.j2
      social_links.html.j2
      social_icon.html.j2  # inline SVG glyphs, keyed by socials[].icon
      theme_toggle.html.j2
  assets/
    style.css              # layout tweaks on top of Pico
    favicon.svg
    icons/                 # source-of-truth SVGs for social glyphs
    images/                # optional local media (gitignored)
  scripts/
    generate.py            # argparse CLI; renders pages
    schema.py              # dataclasses + JSON validation
  dist/                    # generated output; gitignored; uploaded as-is
  .github/workflows/
    lint.yml               # JSON + HTML validation on PRs
    deploy.yml             # wrangler pages deploy on push to main
```

Routing: `content/<page>.json` -> `dist/<page>/index.html`, except `home` which is written to `dist/index.html`.

## Content schema

[`scripts/schema.py`](scripts/schema.py) is the strict source of truth. Top level keys at a glance:

| Key          | Required | Notes                                                                 |
| ------------ | -------- | --------------------------------------------------------------------- |
| `page`       | yes      | `title`, `description`, `canonical_url` required; `og_image`, `lang` optional |
| `person`     | yes      | `name` required; `role`, `location`, `summary`, `avatar` optional     |
| `experience` | optional | list of roles with `company`, `title`, `start`, `end`, optional `bullets` / `url` |
| `education`  | optional | list of degrees with `institution`, `degree`, `start`, `end`          |
| `projects`   | optional | list with `name`, `description`, `screenshot`, `alt`, optional `tech` / `links` |
| `socials`    | optional | list with `label`, `href`, and optional `icon` (one of `github`, `linkedin`, `researchgate`, `google-scholar`) |

The shipped `content/home.example.json` exercises every field, so use it as your reference when authoring `content/home.json`.

### Editing content

1. Copy `content/home.example.json` to a new json file (i.e. `content/home.json`)
2. Edit the fields you want. The generator prints the exact offending field path on validation failure.
3. Run `uv run python scripts/generate.py --check` to confirm the schema is happy, then `uv run python scripts/generate.py` to rebuild.
4. Commit and push.

### Adding a new page

1. Add `content/<page>.json` (or `content/<page>.example.json` to ship a template variant alongside it).
2. Add `templates/<page>.html.j2` (extend `base.html.j2`, include partials as needed).
3. Run `uv run python scripts/generate.py <page>` to render only that page, or leave the argument off to rebuild everything.

## Media

Two delivery modes are supported. Pick one per asset; the generator handles both transparently.

**External URLs (if using this).** Set `person.avatar`, `projects[].screenshot`, and `page.og_image` to absolute `https://` URLs
hosted on a public CDN such as Cloudflare R2. The build never touches them; they are emitted verbatim into the HTML.

One-time R2 setup (outside this repo):

1. Create an R2 bucket (e.g. `your-r2-bucket`).
2. Enable public access via a custom hostname (e.g. `media.<your-domain>`) or the bucket's `pub-<hash>.r2.dev` URL (development only).
3. Upload images via the Cloudflare dashboard or `wrangler r2 object put`. Set `Cache-Control: public, max-age=31536000, immutable` for best performance.
4. Reference the resulting URLs in `content/*.json`.

**Local files (for quick iteration).** Drop images into `assets/images/` and reference them by relative path (e.g. `/assets/images/portrait.jpg`). The `assets/` tree is copied into `dist/assets/` on every build. The `assets/images/` directory itself is gitignored so personal media never lands in your repo by accident.

## Deploy checklist

1. Create a Cloudflare Pages project:
   - Build command: leave empty (upload prebuilt `dist/`).
   - Build output: `dist`.
   - Production branch: `main`.
2. In the repo's GitHub Settings -> Secrets and variables -> Actions, add the
   secrets listed in [.env.example](.env.example):
   - `CLOUDFLARE_API_TOKEN` (token with `Pages:Edit` scope)
   - `CLOUDFLARE_ACCOUNT_ID`
3. (Optional) Add the variable `CLOUDFLARE_PAGES_PROJECT` if the Pages project
   uses a different name.
4. Push to `main`. The Deploy workflow runs Wrangler to upload `dist/`.

## License

[MIT](LICENSE).
