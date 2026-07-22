# Changelog

## 0.1.0a0 - unreleased

- Add configuration-driven entity search, profile, section, and JSON routes.
- Execute bounded parameterized queries across multiple Datasette databases.
- Enforce database visibility and provide direct links back to source tables.
- Render bounded GeoJSON map sections with local Leaflet assets, safe popups,
  configurable legends and basemaps, invalid-row warnings, and table fallback.
- Link configured columns to related dossiers using safely encoded entity IDs,
  with optional presentation-only helper columns and JSON link metadata.
- Let dossier pages inherit an instance's `base.html` and semantic design
  tokens while retaining neutral standalone defaults.
- Add compact responsive profile navigation and keyboard-accessible map
  features with visible focus treatment.
