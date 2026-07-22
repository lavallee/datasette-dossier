# Design

## Boundary

`datasette-dossier` is a presentation and query-routing plugin. It does not
define entity truth, join records by name, conform identifiers, or build a
profile mart. Those responsibilities remain with the databases and contracts
configured by the operator.

## Request flow

```text
stable entity URL
       |
       +-- identity query -> title and context
       |
       +-- ordered section query -> bounded table, key/value, or map preview
       |                              |
       |                              +-- connected detail screen
       |
       +-- JSON representation
```

Each query runs against one attached Datasette database. This avoids SQLite's
cross-database attachment ceiling and lets a dossier span more databases than a
single SQL join. It also makes partial coverage visible: an empty section is an
empty section, not evidence that a value is zero.

Identity-query columns become bound parameters for every section query. This
keeps cross-database joins explicit and code-free where the canonical identity
record already carries the required external identifiers.

## Compatibility posture

The first compatibility range is Datasette 0.65.2 through the stable 0.x line.
The implementation uses the documented `register_routes` and `menu_links`
hooks plus public database, permission, template, URL, and response interfaces.
Datasette 1.0 compatibility will be added to CI and the package constraint only
after the alpha API and configuration contract settle.

## Map boundary

The optional map display consumes explicit GeoJSON returned by an operator's
bounded section query. It does not convert database-native spatial blobs,
discover geometry columns, infer coordinate systems, geocode records, or
decide what a boundary means. Source and conformance owners must publish the
geometry and semantic role; the dossier controls only rendering, safe popup
fields, legend grouping, and fallback access to the selected rows.

## Deliberate omissions

- No writes, saved annotations, or internal database state.
- No general chart grammar; existing visualization plugins can be composed later.
- No automatic schema discovery or guessed joins.
- No domain-specific value formatting.
- No unbounded export from a dossier route.
