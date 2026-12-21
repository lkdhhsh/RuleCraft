# Changelog

## 0.1.0 - Unreleased

Initial public release preparation.

This section is maintained manually for the first release. Starting with `v0.1.0`, Release Please
will open version pull requests and update this changelog from Conventional Commits.

- Reject sync and manifest paths that escape the project through symlinked directories.
- Reject source directories that resolve outside the project root.
- Reject rule and skill assets that resolve outside the project root through symlinks.
- Reject legacy import sources outside the project root before initialization writes files.
- Validate imported Cursor frontmatter and generated destinations before initialization writes files.
- Reject Cursor metadata with invalid value types during import preflight.
- Reject initialization write targets that resolve outside the project through symlinks.
- Validate existing `.gitignore` text before creating initialization files.
- Prevent `diff` from reading destination files outside the project through symlinks.
- Avoid reading external file targets while hashing synchronized directory trees.
- Clean staged files when atomic replacement fails before destination backup.
- Report rendered artifact write failures as sync errors and clean their temporary files.
- Clean temporary manifest files when serialization or disk flush fails.
- Convert asset directory scan failures into user-facing load errors.
- Reject workspace configuration files that resolve outside the project root.
- Reject Windows drive-qualified destinations when reading the sync manifest.
- Add shared `.ai/` configuration and typed loading for rules and skills.
- Add Cursor, Claude Code, Codex, and Antigravity adapters.
- Add manifest-backed synchronization with drift and conflict detection.
- Add `init`, `sync`, `status`, `diff`, and `lint` CLI commands.
- Add copy, symlink, and automatic fallback synchronization modes.
- Add cross-platform CI and a Trusted Publishing workflow for PyPI.
