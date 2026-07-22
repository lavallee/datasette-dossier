from __future__ import annotations

import pytest

from datasette_dossier.config import DossierConfigError, load_definitions


class ConfiguredDatasette:
    def __init__(self, config):
        self.config = config

    def plugin_config(self, name):
        assert name == "datasette-dossier"
        return self.config


def test_rejects_write_query() -> None:
    datasette = ConfiguredDatasette(
        {
            "dossiers": {
                "people": {
                    "title": "People",
                    "identity": {"database": "db", "sql": "delete from people"},
                }
            }
        }
    )
    with pytest.raises(DossierConfigError, match="SELECT or WITH"):
        load_definitions(datasette)


def test_rejects_duplicate_section_ids() -> None:
    section = {"id": "facts", "title": "Facts", "database": "db", "sql": "select 1"}
    datasette = ConfiguredDatasette(
        {
            "dossiers": {
                "people": {
                    "title": "People",
                    "identity": {"database": "db", "sql": "select 1"},
                    "sections": [section, section],
                }
            }
        }
    )
    with pytest.raises(DossierConfigError, match="duplicate ids"):
        load_definitions(datasette)


def test_map_configuration_is_typed_and_bounded() -> None:
    datasette = ConfiguredDatasette(
        {
            "dossiers": {
                "places": {
                    "title": "Places",
                    "identity": {"database": "db", "sql": "select 1"},
                    "sections": [
                        {
                            "id": "where",
                            "title": "Where",
                            "database": "db",
                            "sql": "select geometry, name from places",
                            "display": "map",
                            "map": {
                                "geometry_column": "geometry",
                                "label_column": "name",
                                "popup_columns": ["name"],
                                "legend_column": "kind",
                                "height": 500,
                                "max_zoom": 17,
                            },
                        }
                    ],
                }
            }
        }
    )

    section = load_definitions(datasette)["places"].sections[0]
    assert section.map is not None
    assert section.map.geometry_column == "geometry"
    assert section.map.popup_columns == ("name",)
    assert section.map.height == 500


def test_rejects_map_options_on_non_map_section() -> None:
    datasette = ConfiguredDatasette(
        {
            "dossiers": {
                "places": {
                    "title": "Places",
                    "identity": {"database": "db", "sql": "select 1"},
                    "sections": [
                        {
                            "id": "where",
                            "title": "Where",
                            "database": "db",
                            "sql": "select 1",
                            "map": {},
                        }
                    ],
                }
            }
        }
    )

    with pytest.raises(DossierConfigError, match="requires display: map"):
        load_definitions(datasette)
