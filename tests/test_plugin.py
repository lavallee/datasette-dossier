from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from datasette.app import Datasette


def test_hero_has_no_decorative_side_border() -> None:
    css = (
        Path(__file__).parents[1] / "src" / "datasette_dossier" / "static" / "dossier.css"
    ).read_text(encoding="utf-8")
    hero_rule = css.split(".dossier-hero {", 1)[1].split("}", 1)[0]

    assert "border-left" not in hero_rule
    assert "border-right" not in hero_rule


@pytest.mark.asyncio
async def test_index_search_profile_and_detail(datasette: Datasette) -> None:
    index = await datasette.client.get("/-/dossier")
    search = await datasette.client.get("/-/dossier/schools?q=North")
    profile = await datasette.client.get("/-/dossier/schools/entity~3A1")
    detail = await datasette.client.get("/-/dossier/schools/entity~3A1/enrollment")

    assert index.status_code == 200
    assert "Schools" in index.text
    assert search.status_code == 200
    assert "North Annex" in search.text
    assert "More matches exist" in search.text
    assert profile.status_code == 200
    assert "North School" in profile.text
    assert "North District" in profile.text
    assert "suppressed" not in profile.text
    assert "Showing the first 2 records" in profile.text
    assert "facts/enrollment?entity_id__exact=entity%3A1" in profile.text
    assert 'href="/-/dossier/districts/group~3A1"' in profile.text
    assert "district_id" not in profile.text
    assert "data-dossier-map" in profile.text
    assert "North District" in profile.text
    assert "View 2 mapped records" in profile.text
    assert "dossier-map.js" in profile.text
    assert "dossier-section-rail" in profile.text
    assert "5 sections" in profile.text
    assert "Canonical identifier" in profile.text
    assert "not attached to the current Datasette instance" in profile.text
    assert detail.status_code == 200
    assert "suppressed" in detail.text

    css = await datasette.client.get("/-/static-plugins/datasette-dossier/dossier.css")
    assert css.status_code == 200
    assert ".dossier-hero" in css.text


@pytest.mark.asyncio
async def test_json_routes_are_bounded(datasette: Datasette) -> None:
    profile = await datasette.client.get("/-/dossier/schools/entity~3A1.json")
    detail = await datasette.client.get("/-/dossier/schools/entity~3A1/enrollment.json")

    assert profile.status_code == 200
    payload = profile.json()
    assert payload["identity"]["title"] == "North School"
    district_section = payload["sections"][0]
    assert district_section["display_columns"] == ["district_name"]
    assert district_section["cell_links"] == [{"district_name": "/-/dossier/districts/group~3A1"}]
    assert len(payload["sections"][1]["rows"]) == 2
    assert payload["sections"][1]["has_more"] is True
    map_section = next(section for section in payload["sections"] if section["id"] == "map")
    assert map_section["map_feature_collection"]["type"] == "FeatureCollection"
    assert len(map_section["map_feature_collection"]["features"]) == 2
    assert map_section["map_config"]["height"] == 360
    assert detail.status_code == 200
    assert len(detail.json()["section"]["rows"]) == 3


@pytest.mark.asyncio
async def test_unknown_and_injection_shaped_ids_do_not_escape_binding(
    datasette: Datasette,
) -> None:
    missing = await datasette.client.get("/-/dossier/schools/missing")
    injection = await datasette.client.get("/-/dossier/schools/~27+or+1~3D1+--")
    unknown_section = await datasette.client.get("/-/dossier/schools/entity~3A1/not-a-section")

    assert missing.status_code == 404
    assert injection.status_code == 404
    assert unknown_section.status_code == 404


@pytest.mark.asyncio
async def test_profile_inherits_host_base_template(tmp_path) -> None:
    database = tmp_path / "things.sqlite"
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        create table things (thing_id text primary key, name text not null);
        insert into things values ('thing:1', 'First thing');
        """
    )
    connection.close()
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "base.html").write_text(
        """
        {% extends "default:base.html" %}
        {% block nav %}<div data-host-shell></div>{{ super() }}{% endblock %}
        """,
        encoding="utf-8",
    )
    datasette = Datasette(
        [str(database)],
        metadata={
            "plugins": {
                "datasette-dossier": {
                    "dossiers": {
                        "things": {
                            "title": "Things",
                            "identity": {
                                "database": "things",
                                "sql": (
                                    "select thing_id as id, name as title "
                                    "from things where thing_id = :id"
                                ),
                            },
                        }
                    }
                }
            }
        },
        template_dir=str(templates),
    )

    response = await datasette.client.get("/-/dossier/things/thing~3A1")

    assert response.status_code == 200
    assert "data-host-shell" in response.text


@pytest.mark.asyncio
async def test_database_visibility_is_respected(tmp_path) -> None:
    database = tmp_path / "private.sqlite"
    database.touch()
    datasette = Datasette(
        [str(database)],
        metadata={
            "databases": {"private": {"allow": {"id": "alice"}}},
            "plugins": {
                "datasette-dossier": {
                    "dossiers": {
                        "things": {
                            "title": "Things",
                            "identity": {
                                "database": "private",
                                "sql": "select :id as id, 'Thing' as title",
                            },
                        }
                    }
                }
            },
        },
    )
    response = await datasette.client.get("/-/dossier/things/one")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_invalid_geojson_is_visible_without_breaking_profile(
    datasette: Datasette,
) -> None:
    database = datasette.get_database("facts")
    await database.execute_write(
        """
        insert into map_features values
            ('entity:1', 'bad:1', 'Broken geometry', 'review',
             '{"type":"Polygon"}', '#000000', '#ffffff')
        """
    )
    response = await datasette.client.get("/-/dossier/schools/entity~3A1")

    assert response.status_code == 200
    assert "1 map warning" in response.text
    assert "Polygon.coordinates must be a list" in response.text
    assert "View 3 mapped records" in response.text
