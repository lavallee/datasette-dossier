from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from datasette.app import Datasette


@pytest.fixture
def datasette(tmp_path: Path) -> Datasette:
    identity = tmp_path / "identity.sqlite"
    connection = sqlite3.connect(identity)
    connection.executescript(
        """
        create table entities (
            entity_id text primary key,
            name text not null,
            group_name text not null,
            group_id text not null
        );
        insert into entities values
            ('entity:1', 'North School', 'North District', 'group:1'),
            ('entity:2', 'South School', 'South District', 'group:2'),
            ('entity:3', 'North Annex', 'North District', 'group:1');
        """
    )
    connection.close()

    facts = tmp_path / "facts.sqlite"
    connection = sqlite3.connect(facts)
    connection.executescript(
        """
        create table enrollment (
            entity_id text not null,
            period text not null,
            students integer,
            value_state text not null
        );
        insert into enrollment values
            ('entity:1', '2025', 410, 'reported'),
            ('entity:1', '2024', 399, 'reported'),
            ('entity:1', '2023', null, 'suppressed'),
            ('entity:2', '2025', 250, 'reported');
        create table attributes (
            entity_id text primary key,
            opened integer,
            setting text
        );
        insert into attributes values ('entity:1', 1998, 'Urban');
        create table map_features (
            entity_id text not null,
            feature_id text not null,
            label text not null,
            feature_role text not null,
            geometry text not null,
            stroke text,
            fill text
        );
        insert into map_features values
            ('entity:1', 'district:1', 'North District', 'administrative district',
             '{"type":"Polygon","coordinates":[[[-74.2,40.0],[-74.0,40.0],[-74.0,40.2],[-74.2,40.2],[-74.2,40.0]]]}',
             '#176b58', '#dff1ea'),
            ('entity:1', 'facility:1', 'North School', 'facility',
             '{"type":"Point","coordinates":[-74.1,40.1]}', '#ffffff', '#b42318');
        """
    )
    connection.close()

    metadata = {
        "plugins": {
            "datasette-dossier": {
                "dossiers": {
                    "schools": {
                        "title": "Schools",
                        "description": "Fixture school dossiers.",
                        "identity": {
                            "database": "identity",
                            "sql": """
                                select entity_id as id, name as title,
                                       group_name as subtitle
                                from entities where entity_id = :id
                            """,
                        },
                        "search": {
                            "database": "identity",
                            "sql": """
                                select entity_id as id, name as title,
                                       group_name as subtitle
                                from entities where name like :query order by name
                            """,
                        },
                        "search_limit": 1,
                        "sections": [
                            {
                                "id": "district",
                                "title": "District",
                                "database": "identity",
                                "sql": """
                                    select group_name as district_name,
                                           group_id as district_id
                                    from entities where entity_id = :id
                                """,
                                "display": "key-value",
                                "links": {
                                    "district_name": {
                                        "dossier": "districts",
                                        "id_column": "district_id",
                                    }
                                },
                                "hidden_columns": ["district_id"],
                            },
                            {
                                "id": "enrollment",
                                "title": "Enrollment",
                                "database": "facts",
                                "sql": """
                                    select period, students, value_state
                                    from enrollment where entity_id = :id
                                    order by period desc
                                """,
                                "summary_limit": 2,
                                "detail_limit": 3,
                                "browse": {
                                    "table": "enrollment",
                                    "column": "entity_id",
                                },
                            },
                            {
                                "id": "attributes",
                                "title": "Attributes",
                                "database": "facts",
                                "sql": """
                                    select opened, setting from attributes
                                    where entity_id = :id
                                      and :subtitle = 'North District'
                                """,
                                "display": "key-value",
                            },
                            {
                                "id": "map",
                                "title": "Map",
                                "database": "facts",
                                "sql": """
                                    select feature_id, label, feature_role, geometry,
                                           stroke, fill
                                    from map_features where entity_id = :id
                                    order by feature_id
                                """,
                                "display": "map",
                                "map": {
                                    "popup_columns": ["feature_role"],
                                    "legend_column": "feature_role",
                                    "height": 360,
                                },
                            },
                            {
                                "id": "unattached",
                                "title": "Unattached evidence",
                                "database": "not-attached",
                                "sql": "select :id as id",
                            },
                        ],
                    },
                    "districts": {
                        "title": "Districts",
                        "identity": {
                            "database": "identity",
                            "sql": """
                                select group_id as id, group_name as title
                                from entities where group_id = :id limit 1
                            """,
                        },
                    },
                }
            }
        }
    }
    return Datasette([str(identity), str(facts)], metadata=metadata)
