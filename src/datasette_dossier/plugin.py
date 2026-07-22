from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urlencode

from datasette import hookimpl
from datasette.database import QueryInterrupted
from datasette.utils import tilde_decode, tilde_encode
from datasette.utils.asgi import Forbidden, NotFound, Response

from .config import (
    DossierDefinition,
    QueryDefinition,
    SectionDefinition,
    load_definitions,
)


def _path(datasette: Any, *parts: str) -> str:
    encoded = "/".join(tilde_encode(part) for part in parts)
    return datasette.urls.path(f"/-/dossier/{encoded}")


def _json_path(datasette: Any, *parts: str) -> str:
    return f"{_path(datasette, *parts)}.json"


def _definition(datasette: Any, slug: str) -> DossierDefinition:
    definition = load_definitions(datasette).get(slug)
    if definition is None:
        raise NotFound(f"Unknown dossier type: {slug}")
    return definition


async def _database(datasette: Any, request: Any, name: str) -> Any:
    if name not in datasette.databases:
        raise NotFound(f"Configured database is not available: {name}")
    allowed = await datasette.permission_allowed(
        request.actor,
        "view-database",
        resource=name,
        default=True,
    )
    if not allowed:
        raise Forbidden(f"You do not have permission to view database: {name}")
    return datasette.get_database(name)


async def _query(
    datasette: Any,
    request: Any,
    query: QueryDefinition,
    params: dict[str, Any],
    hard_limit: int,
) -> tuple[list[str], list[dict[str, Any]], bool]:
    database = await _database(datasette, request, query.database)
    bounded_sql = f"select * from ({query.sql}) as _dossier_query limit :_dossier_hard_limit"
    bound = {**params, "limit": hard_limit, "_dossier_hard_limit": hard_limit + 1}
    result = await database.execute(bounded_sql, bound, truncate=False)
    rows = [dict(zip(result.columns, row, strict=True)) for row in result.rows]
    has_more = len(rows) > hard_limit
    return list(result.columns), rows[:hard_limit], has_more


async def _identity(
    datasette: Any, request: Any, definition: DossierDefinition, entity_id: str
) -> dict[str, Any]:
    _, rows, _ = await _query(
        datasette,
        request,
        definition.identity,
        {"id": entity_id},
        1,
    )
    if not rows:
        raise NotFound(f"No {definition.title.lower()} entity found for {entity_id}")
    identity = rows[0]
    if "id" not in identity or "title" not in identity:
        raise RuntimeError("identity query must return id and title columns")
    return identity


def _browse_url(datasette: Any, section: SectionDefinition, identity: dict[str, Any]) -> str | None:
    if section.browse is None:
        return None
    query_values: dict[str, Any] = {}
    for column, parameter in section.browse.filters:
        if parameter not in identity:
            raise RuntimeError(
                f"browse filter for {section.id} references missing identity column {parameter}"
            )
        query_values[f"{column}__exact"] = identity[parameter]
    query = urlencode(query_values)
    return f"{datasette.urls.table(section.database, section.browse.table)}?{query}"


async def _section_payload(
    datasette: Any,
    request: Any,
    definition: DossierDefinition,
    section: SectionDefinition,
    entity_id: str,
    identity: dict[str, Any],
    *,
    detail: bool,
) -> dict[str, Any]:
    limit = section.detail_limit if detail else section.summary_limit
    error = None
    if section.database not in datasette.databases:
        columns, rows, has_more = [], [], False
        error = "This database is not attached to the current Datasette instance."
    else:
        try:
            columns, rows, has_more = await _query(
                datasette,
                request,
                QueryDefinition(section.database, section.sql),
                {**identity, "id": entity_id},
                limit,
            )
        except QueryInterrupted:
            columns, rows, has_more = [], [], False
            error = "This query exceeded Datasette's configured time limit."
    return {
        "id": section.id,
        "title": section.title,
        "description": section.description,
        "database": section.database,
        "display": section.display,
        "empty_message": section.empty_message,
        "error": error,
        "columns": columns,
        "rows": rows,
        "has_more": has_more,
        "limit": limit,
        "detail_url": _path(datasette, definition.id, entity_id, section.id),
        "json_url": _json_path(datasette, definition.id, entity_id, section.id),
        "browse_url": (
            _browse_url(datasette, section, identity)
            if section.database in datasette.databases
            else None
        ),
    }


async def dossier_index(request: Any, datasette: Any) -> Response:
    definitions = load_definitions(datasette)
    dossiers = [
        {
            "id": item.id,
            "title": item.title,
            "description": item.description,
            "searchable": item.search is not None,
            "url": _path(datasette, item.id),
        }
        for item in definitions.values()
    ]
    return Response.html(
        await datasette.render_template(
            "dossier/index.html",
            {"dossiers": dossiers},
            request=request,
        )
    )


async def dossier_search(request: Any, datasette: Any) -> Response:
    definition = _definition(datasette, request.url_vars["dossier"])
    term = (request.args.get("q") or "").strip()
    results: list[dict[str, Any]] = []
    has_more = False
    if term and definition.search:
        _, results, has_more = await _query(
            datasette,
            request,
            definition.search,
            {"query": f"%{term}%", "term": term},
            definition.search_limit,
        )
        for row in results:
            if "id" not in row or "title" not in row:
                raise RuntimeError("search query must return id and title columns")
            row["url"] = _path(datasette, definition.id, str(row["id"]))
    return Response.html(
        await datasette.render_template(
            "dossier/search.html",
            {
                "dossier": definition,
                "term": term,
                "results": results,
                "has_more": has_more,
                "index_url": datasette.urls.path("/-/dossier"),
            },
            request=request,
        )
    )


async def _profile_context(request: Any, datasette: Any) -> dict[str, Any]:
    definition = _definition(datasette, request.url_vars["dossier"])
    entity_id = tilde_decode(request.url_vars["entity_id"])
    identity = await _identity(datasette, request, definition, entity_id)
    sections = await asyncio.gather(
        *(
            _section_payload(
                datasette,
                request,
                definition,
                section,
                entity_id,
                identity,
                detail=False,
            )
            for section in definition.sections
        )
    )
    return {
        "dossier": definition,
        "entity_id": entity_id,
        "identity": identity,
        "sections": sections,
        "search_url": _path(datasette, definition.id),
        "json_url": _json_path(datasette, definition.id, entity_id),
    }


async def dossier_profile(request: Any, datasette: Any) -> Response:
    context = await _profile_context(request, datasette)
    return Response.html(
        await datasette.render_template(
            "dossier/profile.html",
            context,
            request=request,
        )
    )


async def dossier_profile_json(request: Any, datasette: Any) -> Response:
    context = await _profile_context(request, datasette)
    return Response.json(
        {
            "dossier": context["dossier"].id,
            "entity_id": context["entity_id"],
            "identity": context["identity"],
            "sections": context["sections"],
        },
        default=_json_default,
    )


async def _detail_context(request: Any, datasette: Any) -> dict[str, Any]:
    definition = _definition(datasette, request.url_vars["dossier"])
    entity_id = tilde_decode(request.url_vars["entity_id"])
    section_id = request.url_vars["section"]
    section = next((item for item in definition.sections if item.id == section_id), None)
    if section is None:
        raise NotFound(f"Unknown dossier section: {section_id}")
    identity = await _identity(datasette, request, definition, entity_id)
    payload = await _section_payload(
        datasette,
        request,
        definition,
        section,
        entity_id,
        identity,
        detail=True,
    )
    return {
        "dossier": definition,
        "entity_id": entity_id,
        "identity": identity,
        "section": payload,
        "profile_url": _path(datasette, definition.id, entity_id),
    }


async def dossier_section(request: Any, datasette: Any) -> Response:
    context = await _detail_context(request, datasette)
    return Response.html(
        await datasette.render_template(
            "dossier/section.html",
            context,
            request=request,
        )
    )


async def dossier_section_json(request: Any, datasette: Any) -> Response:
    context = await _detail_context(request, datasette)
    return Response.json(
        {
            "dossier": context["dossier"].id,
            "entity_id": context["entity_id"],
            "identity": context["identity"],
            "section": context["section"],
        },
        default=_json_default,
    )


def _json_default(value: Any) -> str:
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


@hookimpl
def register_routes():
    slug = r"(?P<dossier>[a-z0-9][a-z0-9_-]*)"
    entity = r"(?P<entity_id>[^/]+)"
    section = r"(?P<section>[a-z0-9][a-z0-9_-]*)"
    return [
        (rf"^/-/dossier/{slug}/{entity}/{section}\.json$", dossier_section_json),
        (rf"^/-/dossier/{slug}/{entity}/{section}/?$", dossier_section),
        (rf"^/-/dossier/{slug}/{entity}\.json$", dossier_profile_json),
        (rf"^/-/dossier/{slug}/{entity}/?$", dossier_profile),
        (rf"^/-/dossier/{slug}/?$", dossier_search),
        (r"^/-/dossier/?$", dossier_index),
    ]


@hookimpl
def menu_links(datasette: Any):
    if not load_definitions(datasette):
        return []
    return [{"href": datasette.urls.path("/-/dossier"), "label": "Dossiers"}]


@hookimpl
def extra_css_urls(template: str, datasette: Any):
    if template.startswith("dossier/"):
        return [datasette.urls.static_plugins("datasette-dossier", "dossier.css")]
    return []
