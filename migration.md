# Migration: split into a public template + a private deploy

This document records the split between two repositories:

- **Public repo** (this one, `portfolio-cal`, marked as a GitHub template) -
  generic, reusable, no personal data.
- **Private repo** (e.g. `portfolio-cal-deploy`) - your live deploy, contains
  your real `content/home.json` and any local media. Connected to Cloudflare
  Pages.

The public repo is the source of truth for the generator (templates, schema,
scripts, CI). The private repo tracks the public one as an upstream and adds
personal content on top.

---

## 1. What mirrors directly (no edits needed)

These files are generic and reused as-is in both repos:

- `scripts/generate.py` (now supports a `*.example.json` fallback - see section 4)
- `scripts/schema.py`
- `templates/base.html.j2`
- `templates/home.html.j2`
- `templates/partials/about.html.j2`
- `templates/partials/education.html.j2`
- `templates/partials/experience.html.j2`
- `templates/partials/projects.html.j2`
- `templates/partials/project_links.html.j2`
- `templates/partials/social_icon.html.j2`
- `templates/partials/social_links.html.j2`
- `templates/partials/socials.html.j2`
- `assets/style.css`
- `assets/favicon.svg`
- `assets/icons/github.svg`
- `assets/icons/linkedin.svg`
- `assets/icons/researchgate.svg`
- `assets/icons/google-scholar.svg`
- `pyproject.toml`
- `uv.lock`
- `.python-version`
- `.env.example`
- `.github/workflows/lint.yml`
- `.github/workflows/deploy.yml`
- `LICENSE`

## 2. What was sanitised before going public

### 2.1 `content/home.json` -> `content/home.example.json`

The personal content file was renamed to `content/home.example.json` and every
field replaced with a generic placeholder. The example exercises every schema
field so it doubles as documentation:

| Field                    | Public template value                              |
| ------------------------ | -------------------------------------------------- |
| `page.title`             | `"Your Name \| Portfolio"`                         |
| `page.description`       | Generic blurb mentioning "Your Name"               |
| `page.canonical_url`     | `"https://example.com"`                            |
| `page.og_image`          | `"https://example.com/og.png"`                     |
| `person.name`            | `"Your Name"`                                      |
| `person.role`            | `"Your Role \| Your Other Role"`                   |
| `person.summary`         | 2 short placeholder paragraphs                     |
| `person.avatar`          | `https://placehold.co/512x512?text=Avatar`         |
| `experience[*]`          | Two fake entries showing every key                 |
| `education[*]`           | One fake entry showing every key                   |
| `projects[*].screenshot` | `https://placehold.co/1280x720?text=Project+...`   |
| `projects[*].links[*]`   | One with `href` set, one with `href: null, note:` to demo both forms |
| `socials[*].href`        | `https://github.com/your-handle`, etc.             |

### 2.2 `README.md`

Reframed from "Calvin's portfolio" to "a generator template I happen to use
for my own site." New sections:

- **Use this as a template** near the top with the three-command quickstart.
- **Content schema** table summarising the top-level keys with a pointer to
  `scripts/schema.py` as the strict source of truth.
- **Media** section describing both delivery modes (external CDN vs. local
  `assets/images/`).
- A **License** footer pointing to the new `LICENSE` file.

### 2.3 `.env.example`

Already generic - no change needed. The placeholder `SITE_DOMAIN=example.com`
and `MEDIA_DOMAIN=media.example.com` read as template defaults.

## 3. New files added to the public template

- `LICENSE` - MIT.
- `migration.md` - this document.

## 4. Generator patch: ignore `.example.json` files, fall back to them

`scripts/generate.py` now treats `*.example.json` files as fallback content
for the same page id. Two related changes:

- `discover_pages()` collects unique page ids from both `<page>.json` and
  `<page>.example.json` files, so a fresh template clone with only the example
  is still listed as a renderable page.
- A new `resolve_content_path(page_id)` prefers `<page>.json` over
  `<page>.example.json`, and `render_page` / `validate_only` / `generate` all
  use it. When the example is used as a fallback, the generator prints a
  `note:` line so the operator knows.

This means `uv run python scripts/generate.py` on a fresh template clone
produces a previewable demo with placeholder content. Once the operator
creates `content/home.json`, that file takes priority automatically.

### Deferred: `--check` validation of example files

We considered also having `--check` separately validate every
`*.example.json` file regardless of whether a `*.json` override exists. That
would catch schema drift in shipped examples. Skipped for now -
`scripts/generate.py --check` continues to behave as before. Revisit if the
example ever drifts out of sync with the schema.

## 5. `.gitignore` updates

The public repo now ignores personal content and local media:

```
# Personal content - template ships only *.example.json variants.
# Override this rule in a downstream private repo to track your real content.
content/*.json
!content/*.example.json

# Media - template assumes images live on a CDN (e.g. Cloudflare R2).
assets/images/
```

The `!content/*.example.json` line whitelists the example file. In the
**private** deploy repo, override the rule for your real content file:

```
# In the private repo only, opt back in to tracking real content.
!content/home.json
```

Or simply drop the `content/*.json` line in the private repo's `.gitignore`.
Either pattern works.

## 6. Files explicitly NOT moved to the public template

- `assets/images/*` - portrait and project screenshots. Hosted on Cloudflare
  R2 (referenced by absolute URL from the private repo's `content/home.json`)
  and never committed anywhere public.
- `content/home.json` - personal content. Lives only in the private repo.
- `dist/` - already gitignored.
- `.venv/`, `__pycache__/` - already gitignored.
- `.env` - never created (only `.env.example` is tracked).

## 7. Private deploy repo setup (one-time)

The current local checkout will become the **public template**. The personal
content that previously lived here moves to a separate private repository.

1. Create a new private GitHub repo, e.g. `portfolio-cal-deploy`.
2. Mirror the public template as the starting point:

   ```bash
   git clone https://github.com/<you>/portfolio-cal.git portfolio-cal-deploy
   cd portfolio-cal-deploy
   git remote remove origin
   git remote add origin git@github.com:<you>/portfolio-cal-deploy.git
   git remote add upstream https://github.com/<you>/portfolio-cal.git
   ```

3. Add the private content:

   ```bash
   echo "!content/home.json" >> .gitignore
   cp content/home.example.json content/home.json
   # Edit content/home.json with your real bio, experience, projects, etc.
   ```

   If you previously had a `content/home.json` in this repo before the
   migration, paste it back as the contents of the new file (this commit's
   parent history retains it; otherwise it lives in your shell or editor
   buffer).

4. (Optional) If you keep any local media alongside R2-hosted media, drop the
   files into `assets/images/` and override the gitignore rule similarly.
5. Connect Cloudflare Pages to this private repo: Pages dashboard ->
   Connect to GitHub -> pick `portfolio-cal-deploy`. The existing
   `.github/workflows/deploy.yml` works unchanged.
6. Set the two required Actions secrets on the **private** repo:
   `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`.
7. Push:

   ```bash
   git push -u origin main
   ```

The public template repo no longer needs the Cloudflare secrets - its CI only
lints.

## 8. Verification checklist before flipping the public repo public

Run these from a fresh clone of the **public** repo to confirm nothing
personal slipped through:

```bash
# No personal name or handles in tracked files (the example file itself is
# already sanitised, so it should not match this pattern).
rg -n "Calvin Ling|calvinlingtx|calvinling98|UZML5ssAAAAJ" \
   -g '!migration.md' -g '!LICENSE'

# No personal images committed.
git ls-files assets/images/

# No real R2 URLs in tracked files.
rg -n "pub-[a-f0-9]{32}\.r2\.dev|media\.calvinling\.com" \
   -g '!migration.md'

# Build works from the example alone.
uv sync
uv run python scripts/generate.py
test -s dist/index.html && echo "build OK"
```

All four should report no findings (or "build OK" for the last one). If any
do, sanitise further before publishing.

The `LICENSE` file legitimately contains the copyright holder name; that is a
license-attribution use, not personal data leakage, and is excluded from the
grep above.

## 9. Ongoing sync: pulling template improvements into the private deploy

Treat the public repo as upstream:

```bash
cd portfolio-cal-deploy
git fetch upstream
git merge upstream/main          # or: git rebase upstream/main
# Resolve any conflicts. Your private content/home.json should not conflict
# with content/home.example.json since they are different paths.
git push
```

Changes that should flow **public -> private**: template HTML, CSS, scripts,
schema, CI workflow improvements, dependency updates.

Changes that should NOT flow **private -> public**: anything under
`content/home.json` or `assets/images/`. The `.gitignore` rules in section 5
plus careful PR hygiene make this hard to do by accident.

## 10. GitHub-side housekeeping (public repo)

- **Settings -> General -> Template repository**: enable. Gives others a
  "Use this template" button.
- **Settings -> General -> Topics**: add `portfolio-template`, `static-site`,
  `cloudflare-pages`, `jinja2`, `r2`, `python` so the repo is discoverable.
- **Settings -> General -> Description**: rewrite to advertise the generator,
  not your personal site.
- **About -> Website**: link to your live deploy as an example output.
- (Optional) Add a screenshot of the rendered page near the top of the
  `README.md` so the template's output is instantly visible.
