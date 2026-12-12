# datasette-dossier

`datasette-dossier` adds entity-centered views to Datasette. An operator defines
an identity query, an optional search query, and ordered sections that can read
from different attached databases. The plugin provides a profile screen,
connected section screens, and matching JSON routes without copying data into a
new database.

The package is domain-neutral: a dossier can represent a school, person, place,
organization, project, or any other entity with a stable identifier.

## Status

This is an early `0.1.0a0` implementation. It is tested against Datasette
0.65.2. The configuration format may still change before the first stable
release.

## Installation

`datasette-dossier` is not yet published to PyPI. Install directly from GitHub:

```bash
datasette install git+https://github.com/lavallee/datasette-dossier
```

For local development:

```bash
uv sync
uv run datasette --version
uv run pytest
```

## Quickstart

Create two tiny SQLite databases and launch Datasette with the bundled [`examples/schools.metadata.example.yml`](examples/schools.metadata.example.yml):

```bash
python3 - <<'PY'
import sqlite3

with sqlite3.connect("identity.db") as conn:
    conn.execute("create table schools (school_id text, school_name text, district_name text)")
    conn.execute("insert into schools values ('101', 'Columbia High School', 'South Orange-Maplewood')")

with sqlite3.connect("enrollment.db") as conn:
    conn.execute("create table enrollment (school_id text, school_year text, students int, value_state text, source_locator text)")
    conn.execute("insert into enrollment values ('101', '2024-25', 1980, 'reported', 'njdoe-2025')")
PY

uv run datasette identity.db enrollment.db -m examples/schools.metadata.example.yml
```

Open `http://127.0.0.1:8001/-/dossier/schools/101` for the rendered profile, or request `/-/dossier/schools/101.json` for structured output:

```json
{
  "dossier": "schools",
  "entity_id": "101",
  "identity": {
    "id": "101",
    "title": "Columbia High School",
    "subtitle": "South Orange-Maplewood"
  },
  "sections": [
    {
      "id": "enrollment",
      "title": "Enrollment",
      "database": "enrollment",
      "display": "table",
      "rows": [
        {
          "school_year": "2024-25",
          "students": 1980,
          "value_state": "reported",
          "source_locator": "njdoe-2025"
        }
      ],
      "detail_url": "/-/dossier/schools/101/enrollment",
      "json_url": "/-/dossier/schools/101/enrollment.json",
      "browse_url": "/enrollment/enrollment?school_id__exact=101"
    }
  ]
}
```

## Configuration

Add a `datasette-dossier` block to Datasette metadata. Every query is run
against the named Datasette database. Request-derived values are bound as SQL
parameters, never interpolated.

```yaml
plugins:
  datasette-dossier:
    dossiers:
      schools:
        title: Schools
        description: Inspect one school across several published datasets.
        identity:
          database: identity
          sql: |
            select school_id as id, name as title, district_name as subtitle
            from schools
            where school_id = :id
        search:
          database: identity
          sql: |
            select school_id as id, name as title, district_name as subtitle
            from schools
            where name like :query
            order by name
        sections:
          - id: enrollment
            title: Enrollment
            description: Reported enrollment by year.
            database: enrollment
            sql: |
              select school_year, student_count, value_state
              from enrollment
              where school_id = :id
              order by school_year desc
            display: table
            summary_limit: 6
            detail_limit: 100
            browse:
              table: enrollment
              filters:
                school_id: id
```

Identity queries must return `id` and `title`; `subtitle` and `description` are
optional. Search queries use the same aliases and receive `:query` (the search
term wrapped in `%`), `:term` (the literal term), and `:limit`. Section queries
receive `:id`, `:limit`, and every column returned by the identity query. This
lets an identity query expose bound join parameters such as `district_code` or
`external_id` without making sections parse a display identifier.

Section displays can be `table`, `key-value`, or `map`. `summary_limit` controls the
profile preview; `detail_limit` bounds the connected section screen. The plugin
always applies an outer safety limit even when configured SQL omits `:limit`.
`browse.filters` maps source-table columns to identity-query aliases and builds
a filtered link back to Datasette's normal table view. The shorthand `column`
form maps one source column to `id`.

Sections can link a displayed value to another configured dossier without
constructing request URLs in SQL. `links` maps the displayed column to a target
dossier and an ID-bearing query column. Helper columns can be removed from the
HTML table with `hidden_columns`; raw rows and the resolved internal links
remain available from the JSON route.

```yaml
- id: schools
  title: Schools
  database: identity
  sql: |
    select school_name, school_id
    from schools
    where district_id = :id
  links:
    school_name:
      dossier: schools
      id_column: school_id
  hidden_columns: [school_id]
```

Linked dossier names are validated at startup, target identifiers are encoded
by Datasette's URL rules, and null target identifiers render as unlinked text.

Map sections accept GeoJSON geometries, Features, or FeatureCollections from a
configured query column. Each query row becomes one or more map features, with
the other selected columns retained as properties and as a collapsed tabular
fallback. Invalid geometries are skipped with visible row-level warnings rather
than breaking the dossier.

```yaml
- id: geography
  title: Geography
  database: places
  sql: |
    select feature_id, label, feature_role, geometry,
           stroke, fill, "stroke-width", "fill-opacity", "marker-color"
    from map_features
    where entity_id = :id
  display: map
  map:
    geometry_column: geometry
    label_column: label
    popup_columns: [feature_role]
    legend_column: feature_role
    height: 420
    max_zoom: 18
```

The map renderer follows the GeoJSON simplestyle property names `stroke`,
`stroke-width`, `stroke-opacity`, `stroke-dasharray`, `fill`, `fill-opacity`,
`marker-color`, and `marker-size`. The tile URL and attribution can be replaced
or disabled in configuration. Leaflet assets are served locally by the
`datasette-leaflet` dependency; the default OpenStreetMap basemap still requires
network access for tiles.

An unattached database or a query that exceeds Datasette's configured SQL time
limit becomes a visible unavailable section instead of failing the entire
dossier. Other SQL errors remain loud configuration failures.

## Host theming

Dossier templates extend the active Datasette `base.html`, so an instance-level
template can provide its own application shell while stock Datasette remains the
fallback. The bundled stylesheet uses semantic custom properties and adopts
matching host tokens when present:

| Dossier role | Host token | Standalone fallback |
|---|---|---|
| `--dossier-ink` | `--text` | dark neutral text |
| `--dossier-muted` | `--text-muted` | secondary neutral text |
| `--dossier-paper` | `--bg` | pale page background |
| `--dossier-surface` | `--surface` | white panel |
| `--dossier-line` | `--border` | neutral border |
| `--dossier-accent` | `--accent` | green action color |
| `--dossier-accent-soft` | `--accent-surface` | pale action surface |
| `--dossier-focus` | `--border-focus` | visible focus ring |
| `--dossier-font` | `--font-sans` | system sans-serif |
| `--dossier-mono` | `--font-mono` | system monospace |

Hosts can either define the shared tokens or override any `--dossier-*` role on
`body.dossier-page`. Structural classes remain domain-neutral. Profile pages use
a sticky section rail on wide screens and a horizontally scrollable section
index at narrower widths, without hiding or reordering configured sections.

## Routes

- `/-/dossier` lists configured dossier types.
- `/-/dossier/schools?q=columbia` searches one type.
- `/-/dossier/schools/123` shows an entity profile.
- `/-/dossier/schools/123/enrollment` shows a complete bounded section.
- Append `.json` to profile or section routes for machine-readable output.

## Security and data ownership

Configuration is trusted operator input. URL identifiers and search terms are
always SQL parameters. Before running a query, the plugin checks the current
actor's `view-database` permission for the configured database. It does not
create tables, persist state, or execute writes.

Configured queries define what a dossier is allowed to reveal. Operators should
select only intended columns and should not use this plugin to bypass
row-, table-, privacy-, or rights-level policy.

## Why a plugin instead of a dashboard?

Dashboard plugins are well suited to charts and parameterized analytical
layouts. A dossier adds a different primitive: canonical entity lookup,
identity-first navigation, ordered evidence sections, explicit empty states,
bounded detail screens, and one stable URL/JSON representation per entity.

## Non-goals

- **Not a BI or charting dashboard:** Use `datasette-dashboards` or a visualization tool when you need ad-hoc charts and cross-filters.
- **Not a write or CRUD admin UI:** `datasette-dossier` is strictly read-only and never creates tables or mutates data.
- **Not a row-level access-control layer:** It enforces Datasette's `view-database` permission, not per-row or per-column privacy policies.

## Documentation

See [`docs/design.md`](docs/design.md) for architecture notes and [`CHANGELOG.md`](CHANGELOG.md) for release history.

## License

Apache-2.0
