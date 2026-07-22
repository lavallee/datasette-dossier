from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

PLUGIN_NAME = "datasette-dossier"
_SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


class DossierConfigError(ValueError):
    """Raised when plugin configuration is incomplete or unsafe."""


@dataclass(frozen=True)
class QueryDefinition:
    database: str
    sql: str


@dataclass(frozen=True)
class BrowseDefinition:
    table: str
    filters: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class SectionDefinition:
    id: str
    title: str
    database: str
    sql: str
    description: str | None
    display: str
    summary_limit: int
    detail_limit: int
    empty_message: str
    browse: BrowseDefinition | None


@dataclass(frozen=True)
class DossierDefinition:
    id: str
    title: str
    description: str | None
    identity: QueryDefinition
    search: QueryDefinition | None
    search_limit: int
    sections: tuple[SectionDefinition, ...]


def load_definitions(datasette: Any) -> dict[str, DossierDefinition]:
    raw = datasette.plugin_config(PLUGIN_NAME) or {}
    if not isinstance(raw, Mapping):
        raise DossierConfigError(f"{PLUGIN_NAME} configuration must be an object")
    dossiers = raw.get("dossiers", {})
    if not isinstance(dossiers, Mapping):
        raise DossierConfigError("dossiers must be an object keyed by route slug")
    return {str(slug): _dossier(str(slug), value) for slug, value in dossiers.items()}


def _dossier(slug: str, raw: Any) -> DossierDefinition:
    _slug(slug, "dossier")
    data = _mapping(raw, f"dossiers.{slug}")
    identity = _query(data.get("identity"), f"dossiers.{slug}.identity")
    search_raw = data.get("search")
    search = _query(search_raw, f"dossiers.{slug}.search") if search_raw else None
    sections_raw = data.get("sections", [])
    if not _sequence(sections_raw):
        raise DossierConfigError(f"dossiers.{slug}.sections must be a list")
    sections = tuple(_section(slug, index, value) for index, value in enumerate(sections_raw))
    section_ids = [section.id for section in sections]
    if len(section_ids) != len(set(section_ids)):
        raise DossierConfigError(f"dossiers.{slug}.sections contains duplicate ids")
    return DossierDefinition(
        id=slug,
        title=_text(data.get("title"), f"dossiers.{slug}.title"),
        description=_optional_text(data.get("description")),
        identity=identity,
        search=search,
        search_limit=_limit(data.get("search_limit", 25), f"dossiers.{slug}.search_limit", 100),
        sections=sections,
    )


def _section(dossier: str, index: int, raw: Any) -> SectionDefinition:
    path = f"dossiers.{dossier}.sections[{index}]"
    data = _mapping(raw, path)
    section_id = _text(data.get("id"), f"{path}.id")
    _slug(section_id, f"{path}.id")
    display = str(data.get("display", "table"))
    if display not in {"table", "key-value"}:
        raise DossierConfigError(f"{path}.display must be table or key-value")
    browse_raw = data.get("browse")
    browse = None
    if browse_raw is not None:
        browse_data = _mapping(browse_raw, f"{path}.browse")
        filters_raw = browse_data.get("filters")
        if filters_raw is None:
            column = _text(browse_data.get("column"), f"{path}.browse.column")
            filters = ((column, "id"),)
        else:
            filter_data = _mapping(filters_raw, f"{path}.browse.filters")
            filters = tuple(
                (
                    _text(column, f"{path}.browse.filters column"),
                    _text(parameter, f"{path}.browse.filters.{column}"),
                )
                for column, parameter in filter_data.items()
            )
            if not filters:
                raise DossierConfigError(f"{path}.browse.filters cannot be empty")
        browse = BrowseDefinition(
            table=_text(browse_data.get("table"), f"{path}.browse.table"),
            filters=filters,
        )
    return SectionDefinition(
        id=section_id,
        title=_text(data.get("title"), f"{path}.title"),
        database=_text(data.get("database"), f"{path}.database"),
        sql=_sql(data.get("sql"), f"{path}.sql"),
        description=_optional_text(data.get("description")),
        display=display,
        summary_limit=_limit(data.get("summary_limit", 8), f"{path}.summary_limit", 100),
        detail_limit=_limit(data.get("detail_limit", 250), f"{path}.detail_limit", 2000),
        empty_message=str(data.get("empty_message", "No matching records in this dataset.")),
        browse=browse,
    )


def _query(raw: Any, path: str) -> QueryDefinition:
    data = _mapping(raw, path)
    return QueryDefinition(
        database=_text(data.get("database"), f"{path}.database"),
        sql=_sql(data.get("sql"), f"{path}.sql"),
    )


def _mapping(raw: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(raw, Mapping):
        raise DossierConfigError(f"{path} must be an object")
    return raw


def _sequence(raw: Any) -> bool:
    return isinstance(raw, Sequence) and not isinstance(raw, (str, bytes, bytearray))


def _text(raw: Any, path: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise DossierConfigError(f"{path} must be a non-empty string")
    return raw.strip()


def _optional_text(raw: Any) -> str | None:
    if raw is None:
        return None
    value = str(raw).strip()
    return value or None


def _sql(raw: Any, path: str) -> str:
    value = _text(raw, path).rstrip().rstrip(";").strip()
    if not value.lower().startswith(("select", "with")):
        raise DossierConfigError(f"{path} must be a SELECT or WITH query")
    return value


def _slug(value: str, path: str) -> None:
    if not _SLUG.fullmatch(value):
        raise DossierConfigError(f"{path} must match {_SLUG.pattern}")


def _limit(raw: Any, path: str, maximum: int) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or not 1 <= raw <= maximum:
        raise DossierConfigError(f"{path} must be an integer from 1 to {maximum}")
    return raw
