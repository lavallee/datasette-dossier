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
            group_name text not null
        );
        insert into entities values
            ('entity:1', 'North School', 'North District'),
            ('entity:2', 'South School', 'South District'),
            ('entity:3', 'North Annex', 'North District');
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
                                "id": "unattached",
                                "title": "Unattached evidence",
                                "database": "not-attached",
                                "sql": "select :id as id",
                            },
                        ],
                    }
                }
            }
        }
    }
    return Datasette([str(identity), str(facts)], metadata=metadata)
