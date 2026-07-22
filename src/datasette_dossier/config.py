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
class DossierLinkDefinition:
    column: str
    dossier: str
    id_column: str


@dataclass(frozen=True)
class MapDefinition:
    geometry_column: str
    label_column: str | None
    popup_columns: tuple[str, ...]
    legend_column: str | None
    tile_layer: str | None
    tile_attribution: str | None
    height: int
    max_zoom: int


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
    map: MapDefinition | None
    links: tuple[DossierLinkDefinition, ...]
    hidden_columns: tuple[str, ...]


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
    definitions = {str(slug): _dossier(str(slug), value) for slug, value in dossiers.items()}
    for dossier in definitions.values():
        for section in dossier.sections:
            for link in section.links:
                if link.dossier not in definitions:
                    raise DossierConfigError(
                        f"dossiers.{dossier.id}.sections.{section.id}.links.{link.column} "
                        f"references unknown dossier {link.dossier}"
                    )
    return definitions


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
    if display not in {"table", "key-value", "map"}:
        raise DossierConfigError(f"{path}.display must be table, key-value, or map")
    map_definition = _map_definition(data.get("map"), path) if display == "map" else None
    if display != "map" and data.get("map") is not None:
        raise DossierConfigError(f"{path}.map requires display: map")
    links_raw = data.get("links", {})
    links_data = _mapping(links_raw, f"{path}.links")
    links = tuple(
        _dossier_link(column, value, f"{path}.links.{column}")
        for column, value in links_data.items()
    )
    hidden_raw = data.get("hidden_columns", [])
    if not _sequence(hidden_raw):
        raise DossierConfigError(f"{path}.hidden_columns must be a list")
    hidden_columns = tuple(
        _text(value, f"{path}.hidden_columns[{index}]") for index, value in enumerate(hidden_raw)
    )
    if len(hidden_columns) != len(set(hidden_columns)):
        raise DossierConfigError(f"{path}.hidden_columns contains duplicates")
    linked_columns = {link.column for link in links}
    hidden_linked_columns = linked_columns.intersection(hidden_columns)
    if hidden_linked_columns:
        raise DossierConfigError(
            f"{path}.hidden_columns cannot hide linked columns: "
            f"{', '.join(sorted(hidden_linked_columns))}"
        )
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
        map=map_definition,
        links=links,
        hidden_columns=hidden_columns,
    )


def _dossier_link(column: Any, raw: Any, path: str) -> DossierLinkDefinition:
    data = _mapping(raw, path)
    dossier = _text(data.get("dossier"), f"{path}.dossier")
    _slug(dossier, f"{path}.dossier")
    return DossierLinkDefinition(
        column=_text(column, f"{path} column"),
        dossier=dossier,
        id_column=_text(data.get("id_column"), f"{path}.id_column"),
    )


def _map_definition(raw: Any, section_path: str) -> MapDefinition:
    path = f"{section_path}.map"
    data = _mapping({} if raw is None else raw, path)
    popup_raw = data.get("popup_columns", [])
    if not _sequence(popup_raw):
        raise DossierConfigError(f"{path}.popup_columns must be a list")
    popup_columns = tuple(
        _text(value, f"{path}.popup_columns[{index}]") for index, value in enumerate(popup_raw)
    )
    return MapDefinition(
        geometry_column=_text(data.get("geometry_column", "geometry"), f"{path}.geometry_column"),
        label_column=_optional_text(data.get("label_column", "label")),
        popup_columns=popup_columns,
        legend_column=_optional_text(data.get("legend_column")),
        tile_layer=_optional_text(
            data.get("tile_layer", "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png")
        ),
        tile_attribution=_optional_text(
            data.get("tile_attribution", "© OpenStreetMap contributors")
        ),
        height=_limit(data.get("height", 420), f"{path}.height", 900, minimum=180),
        max_zoom=_limit(data.get("max_zoom", 18), f"{path}.max_zoom", 22),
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


def _limit(raw: Any, path: str, maximum: int, *, minimum: int = 1) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or not minimum <= raw <= maximum:
        raise DossierConfigError(f"{path} must be an integer from {minimum} to {maximum}")
    return raw
