"""Content schema for portfolio pages.

Loads and validates page JSON into typed dataclasses so the generator can rely on
shape guarantees and report problems with the exact offending field path.

The schema is intentionally permissive on optional fields (e.g. project links)
and strict on the fields that affect SEO / AI parseability (title, description,
person.name, alt text).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class SchemaError(ValueError):
    """Raised when JSON content does not match the expected schema."""


@dataclass(frozen=True)
class PageMeta:
    title: str
    description: str
    canonical_url: str
    og_image: str | None = None
    lang: str = "en"


@dataclass(frozen=True)
class Person:
    name: str
    role: str
    location: str
    summary: str
    avatar: str | None = None


@dataclass(frozen=True)
class Experience:
    company: str
    title: str
    start: str
    end: str
    bullets: tuple[str, ...] = ()
    url: str | None = None


@dataclass(frozen=True)
class Education:
    institution: str
    degree: str
    start: str
    end: str
    bullets: tuple[str, ...] = ()
    url: str | None = None


@dataclass(frozen=True)
class ProjectLink:
    label: str
    href: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class Project:
    name: str
    description: str
    screenshot: str
    alt: str
    tech: tuple[str, ...] = ()
    links: tuple[ProjectLink, ...] = ()


@dataclass(frozen=True)
class Social:
    label: str
    href: str
    icon: str | None = None


@dataclass(frozen=True)
class PageContent:
    page: PageMeta
    person: Person
    experience: tuple[Experience, ...] = ()
    education: tuple[Education, ...] = ()
    projects: tuple[Project, ...] = ()
    socials: tuple[Social, ...] = ()


def _require(value: Any, path: str) -> Any:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise SchemaError(f"Missing required field: {path}")
    return value


def _optional_str(value: Any, path: str) -> str:
    """Return a string field that may be blank or omitted."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise SchemaError(f"Expected string at {path}, got {type(value).__name__}")
    return value.strip()


def _optional_url(value: Any) -> str | None:
    """Return a URL when set, or None when omitted or blank."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise SchemaError(f"Expected string or null, got {type(value).__name__}")
    stripped = value.strip()
    return stripped or None


def _require_dict(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SchemaError(f"Expected object at {path}, got {type(value).__name__}")
    return value


def _require_list(value: Any, path: str) -> list[Any]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise SchemaError(f"Expected array at {path}, got {type(value).__name__}")
    return value


def _str_tuple(value: Any, path: str) -> tuple[str, ...]:
    items = _require_list(value, path)
    out: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, str):
            raise SchemaError(f"Expected string at {path}[{i}], got {type(item).__name__}")
        out.append(item)
    return tuple(out)


def _parse_page(raw: dict[str, Any]) -> PageMeta:
    page = _require_dict(raw.get("page"), "page")
    return PageMeta(
        title=_require(page.get("title"), "page.title"),
        description=_require(page.get("description"), "page.description"),
        canonical_url=_require(page.get("canonical_url"), "page.canonical_url"),
        og_image=_optional_url(page.get("og_image")),
        lang=_optional_str(page.get("lang"), "page.lang") or "en",
    )


def _parse_person(raw: dict[str, Any]) -> Person:
    person = _require_dict(raw.get("person"), "person")
    return Person(
        name=_require(person.get("name"), "person.name"),
        role=_optional_str(person.get("role"), "person.role"),
        location=_optional_str(person.get("location"), "person.location"),
        summary=_optional_str(person.get("summary"), "person.summary"),
        avatar=_optional_url(person.get("avatar")),
    )


def _parse_experience(items: list[Any]) -> tuple[Experience, ...]:
    out: list[Experience] = []
    for i, item in enumerate(items):
        path = f"experience[{i}]"
        d = _require_dict(item, path)
        out.append(
            Experience(
                company=_require(d.get("company"), f"{path}.company"),
                title=_require(d.get("title"), f"{path}.title"),
                start=_require(d.get("start"), f"{path}.start"),
                end=_require(d.get("end"), f"{path}.end"),
                bullets=_str_tuple(d.get("bullets"), f"{path}.bullets"),
                url=_optional_url(d.get("url")),
            )
        )
    return tuple(out)


def _parse_education(items: list[Any]) -> tuple[Education, ...]:
    out: list[Education] = []
    for i, item in enumerate(items):
        path = f"education[{i}]"
        d = _require_dict(item, path)
        out.append(
            Education(
                institution=_require(d.get("institution"), f"{path}.institution"),
                degree=_require(d.get("degree"), f"{path}.degree"),
                start=_require(d.get("start"), f"{path}.start"),
                end=_require(d.get("end"), f"{path}.end"),
                bullets=_str_tuple(d.get("bullets"), f"{path}.bullets"),
                url=_optional_url(d.get("url")),
            )
        )
    return tuple(out)


def _parse_project_links(items: list[Any], base_path: str) -> tuple[ProjectLink, ...]:
    out: list[ProjectLink] = []
    for i, item in enumerate(items):
        path = f"{base_path}.links[{i}]"
        d = _require_dict(item, path)
        label = _require(d.get("label"), f"{path}.label")
        href = _optional_url(d.get("href"))
        note = _optional_str(d.get("note"), f"{path}.note") or None
        if href and not href.startswith(("http://", "https://", "//")):
            raise SchemaError(f"{path}.href: expected http(s) URL, got {href!r}")
        out.append(ProjectLink(label=label, href=href, note=note))
    return tuple(out)


def _parse_projects(items: list[Any]) -> tuple[Project, ...]:
    out: list[Project] = []
    for i, item in enumerate(items):
        path = f"projects[{i}]"
        d = _require_dict(item, path)
        out.append(
            Project(
                name=_require(d.get("name"), f"{path}.name"),
                description=_require(d.get("description"), f"{path}.description"),
                screenshot=_require(d.get("screenshot"), f"{path}.screenshot"),
                alt=_require(d.get("alt"), f"{path}.alt"),
                tech=_str_tuple(d.get("tech"), f"{path}.tech"),
                links=_parse_project_links(_require_list(d.get("links"), f"{path}.links"), path),
            )
        )
    return tuple(out)


def _parse_socials(items: list[Any]) -> tuple[Social, ...]:
    out: list[Social] = []
    for i, item in enumerate(items):
        path = f"socials[{i}]"
        d = _require_dict(item, path)
        out.append(
            Social(
                label=_require(d.get("label"), f"{path}.label"),
                href=_require(d.get("href"), f"{path}.href"),
                icon=_optional_str(d.get("icon"), f"{path}.icon") or None,
            )
        )
    return tuple(out)


def parse_content(raw: dict[str, Any]) -> PageContent:
    """Validate and convert a raw JSON dict into a PageContent dataclass tree."""
    root = _require_dict(raw, "<root>")
    return PageContent(
        page=_parse_page(root),
        person=_parse_person(root),
        experience=_parse_experience(_require_list(root.get("experience"), "experience")),
        education=_parse_education(_require_list(root.get("education"), "education")),
        projects=_parse_projects(_require_list(root.get("projects"), "projects")),
        socials=_parse_socials(_require_list(root.get("socials"), "socials")),
    )


def load_content(path: Path) -> PageContent:
    """Read a JSON file from disk and return validated content."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SchemaError(f"Cannot read {path}: {exc}") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"Invalid JSON in {path}: {exc}") from exc
    return parse_content(raw)
