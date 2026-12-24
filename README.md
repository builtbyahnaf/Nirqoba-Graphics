# Nirqoba Graphics

Nirqoba Graphics is the first-party, modular graphics library for Nirqoba. It
presents a backend-independent public API and implements it first on Windows x64
with Vulkan. The library is versioned independently from the compiler and is
validated against a pinned Nirqoba toolchain before each release.

## Importing

```nirqoba
import nirqoba_graphics as gfx;          // root package API
import nirqoba_graphics.render as ngr;   // one public subsystem
import nirqoba_graphics.vulkan as vk;    // explicit Vulkan backend entry points
import nirqoba_graphics.compute as compute;
```

Importing a module only binds compile-time names. No import loads a graphics
driver, creates a window, or allocates a GPU resource. A module initializes only
the backend objects a program explicitly creates through its API.

## Package layout

| Module | Responsibility |
|---|---|
| `graphics` (`nirqoba_graphics`) | Root facade: version, errors, backend model, shared public handles |
| `core` | Device, adapter, queue, surface, capabilities |
| `render` | Rendering, render targets, render graph, high-level renderer |
| `buffer` | Vertex, index, uniform, storage, and staging buffers |
| `texture` | Images, samplers, views, and uploads |
| `shader` | SPIR-V modules, pipeline layouts, and pipelines |
| `mesh` | Vertex/index data and mesh upload helpers |
| `material` | Material descriptions and parameter binding |
| `compute` | Compute pipelines, dispatch, synchronization, readback |
| `math` | Cameras and transforms on `math3d` |
| `surface` | Window surfaces, swapchains, and frames |
| `vulkan` | Explicit Vulkan backend facade (the only backend-specific public module) |
| `internal` | Private implementation layer; not a stable public API |

## Platform and validation

- **Validated:** Windows x64 with Vulkan 1.x (real hardware and software ICD
  where available).
- **Not claimed:** Linux, macOS, mobile, ray tracing, or advanced global
  illumination. Platform and backend boundaries are kept portable, but only
  Windows x64 + Vulkan is validated for `0.1.0`.

## Development setup

The checkout mirrors the SDK layout with `lib/nirqoba_graphics/` beside the
shared `lib/vulkan`, `lib/win32`, and `lib/std` libraries. Those sibling
libraries are linked locally and git-ignored:

```powershell
powershell -File scripts/setup-dev-deps.ps1 -CoreRoot "D:\Actual Project Files\Project Nirqoba"
```

Then run the project tests with the pinned development compiler:

```powershell
& "D:\Actual Project Files\Project Nirqoba\build\msvc-dev\bin\nirqoba.exe" test --no-warnings
```

See [docs/architecture.md](docs/architecture.md) for design rules and
[docs/api-boundaries.md](docs/api-boundaries.md) for the public contract.
