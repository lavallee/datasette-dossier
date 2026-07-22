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

```bash
datasette install datasette-dossier
```

For local development:

```bash
uv sync
uv run datasette --version
uv run pytest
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

Section displays can be `table` or `key-value`. `summary_limit` controls the
profile preview; `detail_limit` bounds the connected section screen. The plugin
always applies an outer safety limit even when configured SQL omits `:limit`.
`browse.filters` maps source-table columns to identity-query aliases and builds
a filtered link back to Datasette's normal table view. The shorthand `column`
form maps one source column to `id`.

An unattached database or a query that exceeds Datasette's configured SQL time
limit becomes a visible unavailable section instead of failing the entire
dossier. Other SQL errors remain loud configuration failures.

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

## License

Apache-2.0
