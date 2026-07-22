from __future__ import annotations

import pytest
from datasette.app import Datasette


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
    assert "not attached to the current Datasette instance" in profile.text
    assert detail.status_code == 200
    assert "suppressed" in detail.text


@pytest.mark.asyncio
async def test_json_routes_are_bounded(datasette: Datasette) -> None:
    profile = await datasette.client.get("/-/dossier/schools/entity~3A1.json")
    detail = await datasette.client.get("/-/dossier/schools/entity~3A1/enrollment.json")

    assert profile.status_code == 200
    payload = profile.json()
    assert payload["identity"]["title"] == "North School"
    assert len(payload["sections"][0]["rows"]) == 2
    assert payload["sections"][0]["has_more"] is True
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
