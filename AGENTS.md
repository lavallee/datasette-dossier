# datasette-dossier operating notes

This repository is an independently releasable Datasette plugin.

- Keep the core package domain-neutral. Schools, people, places, and other
  entity types belong in configuration and examples, not hard-coded branches.
- Treat configured databases as read-only. The plugin must not create tables,
  save state, or execute writes.
- Bind all request-derived values as SQL parameters. Configuration is trusted
  operator input, but URLs and search terms are not.
- Respect Datasette database visibility before executing a configured query.
- Preserve bounded result sets and make truncation visible.
- Never use a colored left/right border as decoration on a hero, page header,
  card, callout, or notice. Use hierarchy, spacing, a surface tint, or a full
  border; reserve neutral side rules for real structural division.
- Add behavior through documented Datasette hooks and test against the oldest
  supported stable release before widening compatibility claims.
- Stage named paths and run `scripts/doctor.sh` before committing.
