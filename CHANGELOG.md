# Changelog

All notable changes to Nirqoba Graphics are documented in this file. The library
uses its own release version, independent of the Nirqoba compiler version.

## [Unreleased]

### Added

- Standard SDK-style package layout under `lib/nirqoba_graphics/` with root
  `graphics.nrqba` and independently importable public submodules.
- Backend-independent foundation types: `BackendKind`, `ErrorKind`,
  `GraphicsError`, `QueueKind`, `BackendInfo`, `AdapterInfo`,
  `DeviceCapabilities`, and `DeviceInfo`.
- Local development setup script for linking SDK sibling libraries; links are
  git-ignored and never committed.
- Compiler prerequisite in the core Nirqoba repository: dotted package
  submodule imports and lazy package-graph mappings.
