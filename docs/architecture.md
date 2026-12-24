# Architecture

## Goals

Nirqoba Graphics is a standalone, first-party package under
`lib/nirqoba_graphics/`. It reuses the Nirqoba SDK's existing `vulkan`, `win32`,
`math3d`, `image`, and `font` foundations instead of shipping duplicate loaders,
window systems, or math code. It is intentionally smaller than a game engine:
no editor, physics, ray tracing, or advanced global illumination belongs in the
MVP.

## Layers

```
consumer module
   |
   +-- nirqoba_graphics                 root facade (version, errors, backend model)
   +-- nirqoba_graphics.<subsystem>     public subsystem API (core/render/buffer/...)
                 |
                 v
        nirqoba_graphics.internal       private backend-neutral state + native objects
                 |
                 v
     lib/vulkan, lib/win32, lib/std/*   existing SDK foundations
```

### Public layer

- `graphics.nrqba` owns the shared public types that do not depend on a
  backend: error categories, backend kinds, adapter/device descriptions, and
  capability flags. Backend lifecycle and resource classes are added to this
  root API as their phases land.
- Each public subsystem file is flat directly beside `graphics.nrqba`, so the
  compiler's package graph registers it as `nirqoba_graphics.<stem>` and only
  loads it when imported. A consumer may import the root package, a single
  submodule, or several submodules independently.
- Submodules import the root module for shared types. They do not import one
  another's implementations; cross-subsystem calls go through shared public
  types or the internal layer. This avoids coupled initialization.
- `vulkan.nrqba` is the only public module allowed to name Vulkan-specific
  concepts. Everything else uses backend-independent enums, structs, and
  handles. Raw `Vk*` handles, `VkResult`, and PFN tables stay private.

### Internal layer

`internal.nrqba` (and its private sibling files under
`lib/nirqoba_graphics/internal/`) owns every native object, dispatch table,
memory mapping, and synchronization primitive. Its declarations are visible to
sibling modules only because Nirqoba has no friend-module visibility; they are
not a supported consumer API and are not documented in the reference.

The internal layer has no module-level/static constructors that touch the GPU.
Loading a module must never call `LoadLibrary`, enumerate adapters, create a
window, or allocate GPU memory.

## Ownership and lifetimes

- Public `Instance`, `Adapter`, `Device`, `Queue`, `Surface`, resource, and
  pipeline values are handles with explicit ownership. Passing one to another
  object does not transfer ownership unless an API says so.
- `destroy()` releases the object once. Double destroy is a safe no-op. A
  device must be idle before its dependents are released; high-level shutdown
  helpers enforce that order.
- GPU execution lifetime is separate from lexical CPU scope. Submitted command
  buffers may still reference buffers/images after a function returns, so
  resource release is deferred until verified completion (fences first, timeline
  semaphores where supported).
- Every creation path records what it acquired and rolls it back on failure in
  reverse order: views -> images -> memory -> buffers -> device -> surface ->
  instance.

## Error and naming conventions

- Functions that can fail return `GraphicsError` or write one through an output
  parameter; constructors expose a `bool`-returning `try_*` form plus a
  `GraphicsError` out parameter when a usable handle is still required.
- `ErrorKind` is stable public API. `GraphicsError.code` carries the native
  result (`VkResult` on Vulkan) for diagnostics without exposing native types.
- Types and enum variants are PascalCase; functions, methods, fields, and locals
  are snake_case. Native Vulkan names are never re-exported from public modules.

## Backend selection and capabilities

`BackendKind.Auto` resolves at instance creation time to the highest-priority
compiled-in backend that can initialize. `BackendKind.Vulkan` forces Vulkan and
fails with `BackendUnavailable` when its loader, instance extensions, or a
usable adapter is missing. `BackendKind.Null` is a deterministic, allocation-free
test backend.

Capability queries are snapshots. A `DeviceCapabilities` value reports API
level, push-constant limit, 2D image limit, color attachment count, and feature
switches discovered from the real adapter/device. Unsupported features report
`false`/zero rather than being assumed.

## Package distribution

The library is versioned independently (`0.1.0` for the MVP release
candidate). Its `Nirqoba.toml` declares its package name, library entry point,
and dependencies on SDK libraries. A distributor pins a known-compatible
graphics release per compiler/runtime distribution; programs that never import a
graphics module do not link Vulkan or acquire graphics dependencies. The
compiler never silently substitutes the latest release.
