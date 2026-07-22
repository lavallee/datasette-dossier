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
