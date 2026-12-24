# Validation

## Current scope

Phase 1 validation covers package resolution, public module independence,
transitive shared types, lazy loading, and absence of import-time side effects.

Validated toolchain:

- Nirqoba development compiler built from `Project Nirqoba` at commit
  `895781af` (dotted package submodule import support).
- Windows x64.

## Commands

```powershell
powershell -File scripts/setup-dev-deps.ps1 -CoreRoot "D:\Actual Project Files\Project Nirqoba"
& "D:\Actual Project Files\Project Nirqoba\build\msvc-dev\bin\nirqoba.exe" test --no-warnings
```

## What the tests prove

- `import nirqoba_graphics as gfx;` resolves the root library entry.
- `import nirqoba_graphics.render as ngr;`, `.vulkan`, `.compute`, and other
  submodules resolve only the named submodule and its transitive root import.
- Root and submodule types are identical (`gfx.GraphicsError` and
  `ncore.GraphicsError` unify in function signatures).
- Package-level helpers are pure: version, backend description, capability
  defaults, and error naming do not touch the OS or GPU.
- Unimported sibling submodules are never parsed or loaded (compiler-level
  fixture `dotted_package_imports` in the core repository).

Later phases extend this document with real Vulkan hardware results, rollback
tests, resource lifetime tests, pipeline/recording tests, benchmarks, and stress
coverage as they are implemented.
