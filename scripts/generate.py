#!/usr/bin/env python3
"""Render static HTML pages from JSON content using Jinja2 templates.

Usage:
    python scripts/generate.py              # render every page in content/
    python scripts/generate.py all          # same as above
    python scripts/generate.py home         # render only content/home.json
    python scripts/generate.py --list       # list discoverable pages
    python scripts/generate.py --check      # validate JSON without writing dist/

Routing rules:
    content/home.json    -> dist/index.html
    content/<page>.json  -> dist/<page>/index.html

Assets in assets/ are copied to dist/assets/ on every successful run.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import shutil
import sys
from pathlib import Path
from typing import Iterable

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

# Allow running as `python scripts/generate.py` or `python -m scripts.generate`.
SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from schema import PageContent, SchemaError, load_content  # noqa: E402

CONTENT_DIR = PROJECT_ROOT / "content"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
ASSETS_DIR = PROJECT_ROOT / "assets"
DIST_DIR = PROJECT_ROOT / "dist"

HOME_PAGE_ID = "home"


def asset_prefix_for(page_id: str) -> str:
    """Relative path from a generated HTML file to dist/assets/."""
    return "assets/" if page_id == HOME_PAGE_ID else "../assets/"


def resolve_asset_url(url: str | None, prefix: str) -> str | None:
    """Rewrite bundled asset paths for the page depth; leave external URLs unchanged."""
    if not url:
        return None
    if url.startswith(("http://", "https://", "//")):
        return url
    path = url.lstrip("/")
    if path.startswith("assets/"):
        path = path.removeprefix("assets/")
    return f"{prefix}{path}"


def discover_pages() -> list[str]:
    """Return sorted page ids based on JSON files under content/.

  Both ``<page>.json`` and ``<page>.example.json`` (the template fallback
  shipped with the repo) contribute the same page id, so a fresh clone with
  only ``*.example.json`` files is still listed as renderable.
    """
    if not CONTENT_DIR.exists():
        return []
    ids: set[str] = set()
    for path in CONTENT_DIR.glob("*.json"):
        if path.name.endswith(".example.json"):
            ids.add(path.name[: -len(".example.json")])
        else:
            ids.add(path.stem)
    return sorted(ids)


def resolve_content_path(page_id: str) -> Path | None:
    """Return the content file for a page id, if any.

    Prefers ``<page>.json`` over ``<page>.example.json``. Returns ``None``
    when neither file exists.
    """
    primary = CONTENT_DIR / f"{page_id}.json"
    if primary.exists():
        return primary
    fallback = CONTENT_DIR / f"{page_id}.example.json"
    if fallback.exists():
        return fallback
    return None


def content_path(page_id: str) -> Path:
    return CONTENT_DIR / f"{page_id}.json"


def template_name(page_id: str) -> str:
    return f"{page_id}.html.j2"


def output_path(page_id: str) -> Path:
    if page_id == HOME_PAGE_ID:
        return DIST_DIR / "index.html"
    return DIST_DIR / page_id / "index.html"


def build_json_ld(content: PageContent) -> str:
    """Build a minimal schema.org Person JSON-LD blob for the page."""
    data: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": content.person.name,
        "jobTitle": content.person.role,
        "description": content.person.summary,
        "url": content.page.canonical_url,
    }
    if content.person.location:
        data["homeLocation"] = {"@type": "Place", "name": content.person.location}
    if content.person.avatar:
        data["image"] = content.person.avatar
    if content.socials:
        data["sameAs"] = [s.href for s in content.socials]
    return json.dumps(data, indent=2, ensure_ascii=False)


def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(enabled_extensions=("html", "j2", "html.j2")),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )

    def asset_url(url: str | None) -> str | None:
        return resolve_asset_url(url, env.globals.get("_asset_prefix", "assets/"))

    env.filters["asset_url"] = asset_url
    return env


def render_page(env: Environment, page_id: str, content_file: Path) -> str:
    content = load_content(content_file)
    asset_prefix = asset_prefix_for(page_id)
    env.globals["_asset_prefix"] = asset_prefix
    template = env.get_template(template_name(page_id))
    avatar = resolve_asset_url(content.person.avatar, asset_prefix)
    return template.render(
        page=content.page,
        person=content.person,
        avatar=avatar,
        experience=content.experience,
        education=content.education,
        projects=content.projects,
        socials=content.socials,
        json_ld=build_json_ld(content),
        year=_dt.datetime.now(_dt.UTC).year,
        asset_prefix=asset_prefix,
    )


def copy_assets() -> None:
    if not ASSETS_DIR.exists():
        return
    dest = DIST_DIR / "assets"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(ASSETS_DIR, dest)


def write_page(page_id: str, html: str) -> Path:
    out = output_path(page_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def validate_only(page_ids: Iterable[str]) -> int:
    failures: list[str] = []
    for page_id in page_ids:
        path = resolve_content_path(page_id)
        if path is None:
            failures.append(f"{page_id}: missing content file")
            print(f"  FAIL {page_id}: content file not found")
            continue
        try:
            load_content(path)
            print(f"  OK   {page_id} ({path})")
        except SchemaError as exc:
            failures.append(f"{page_id}: {exc}")
            print(f"  FAIL {page_id}: {exc}")
    if failures:
        print(f"\nValidation failed for {len(failures)} page(s).")
        return 1
    print("\nAll pages validated.")
    return 0


def generate(page_ids: Iterable[str]) -> int:
    if not TEMPLATES_DIR.exists():
        print(f"ERROR: templates directory not found: {TEMPLATES_DIR}")
        return 1
    env = make_env()
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    for page_id in page_ids:
        content_file = resolve_content_path(page_id)
        if content_file is None:
            failures.append(f"{page_id}: missing content file")
            print(f"  FAIL {page_id}: content file not found")
            continue
        template_path = TEMPLATES_DIR / template_name(page_id)
        if not template_path.exists():
            failures.append(f"{page_id}: missing {template_path}")
            print(f"  FAIL {page_id}: template not found ({template_path.name})")
            continue
        if content_file.name.endswith(".example.json"):
            print(f"  note: {page_id} using fallback {content_file.name}")
        try:
            html = render_page(env, page_id, content_file)
        except SchemaError as exc:
            failures.append(f"{page_id}: {exc}")
            print(f"  FAIL {page_id}: {exc}")
            continue
        out = write_page(page_id, html)
        rel = out.relative_to(PROJECT_ROOT)
        print(f"  OK   {page_id} -> {rel}")
    copy_assets()
    if failures:
        print(f"\nGeneration failed for {len(failures)} page(s).")
        return 1
    print("\nGeneration complete.")
    return 0


def resolve_pages(arg: str | None, all_pages: list[str]) -> list[str]:
    """Map the CLI argument to a list of page ids to act on."""
    if arg is None or arg == "all":
        return all_pages
    arg = arg.removesuffix(".example.json").removesuffix(".json")
    if "/" in arg or "\\" in arg:
        arg = Path(arg).stem
    return [arg]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="generate.py",
        description="Render static HTML from JSON content via Jinja2.",
    )
    parser.add_argument(
        "page",
        nargs="?",
        help="Page id (e.g. 'home') or 'all'. Defaults to 'all'.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--list",
        action="store_true",
        help="List discoverable pages and exit.",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Validate JSON content without writing to dist/.",
    )

    args = parser.parse_args(argv)
    all_pages = discover_pages()

    if args.list:
        if not all_pages:
            print("No pages found in content/.")
            return 0
        for page_id in all_pages:
            print(page_id)
        return 0

    if not all_pages:
        print(f"ERROR: no JSON files found under {CONTENT_DIR}")
        return 1

    pages = resolve_pages(args.page, all_pages)
    unknown = [p for p in pages if p not in all_pages]
    if unknown:
        print(f"ERROR: unknown page(s): {', '.join(unknown)}")
        print(f"Available: {', '.join(all_pages)}")
        return 1

    if args.check:
        return validate_only(pages)
    return generate(pages)


if __name__ == "__main__":
    sys.exit(main())
