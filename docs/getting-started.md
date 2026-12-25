# Getting Started and Project Integration

Nirqoba Graphics is the independently versioned graphics library for Nirqoba.
This guide covers the `0.1.0` release candidate: what to install, how to pin it
in an application, how to build and test the checkout, and how to run the
examples.

## Release status and requirements

| Item | Requirement for `0.1.0` |
| --- | --- |
| Operating system | Windows x64. This is the only validated platform. Linux, macOS, and mobile are not implemented or claimed. |
| Graphics backend | Vulkan 1.x through `vulkan-1.dll`, loaded lazily on first instance creation. The validated machine uses an Intel Iris Xe adapter and Vulkan 1.4.3. |
| Nirqoba compiler | A compiler that includes dotted package submodule imports and lazy package-graph mappings. In the core Nirqoba repository this landed as `feat(imports): resolve dotted package submodule imports` (commit `895781af`). |
| Shared SDK libraries | `lib/vulkan` (loader and `VK_KHR_win32_surface` binding), `lib/win32` (windows and events), and `lib/std` (`math3d`, `image`, `fs`, and the standard library). These are reused, not duplicated by this package. |
| Windowed programs | Link `vulkan-1`, `user32`, `kernel32`, `gdi32`, `winmm`, and `nirqoba_image` on the validated Windows build. Offscreen and compute programs still link the package the same way. |
| Shader tooling | None at build or run time. Shaders are precompiled SPIR-V binaries committed with the tests and examples. |

The library does not depend on `lib/gpu`, and the package version is
independent of the compiler version. A distributor pins a graphics release
that is known compatible with its compiler/runtime distribution rather than
silently picking the newest one.

Release status in one line: `0.1.0` is a local release candidate on Windows x64
with real-hardware Vulkan validation; it has no Vulkan validation-layer run and
has not been pushed or published.

## Package layout

The package lives under `lib/nirqoba_graphics/`:

| File | Public entry point | Responsibility |
| --- | --- | --- |
| `graphics.nrqba` | `nirqoba_graphics` | Root facade and owning public types: version, errors, backend model, descriptors, handles, and high-level helpers. |
| `core.nrqba` | `nirqoba_graphics.core` | Aliases for instance, adapter, device, queue, surface, and capabilities; instance creation and error helpers. |
| `render.nrqba` | `nirqoba_graphics.render` | Render pass, render target, swapchain, render graph, statistics, timing, and post-process aliases and helpers. |
| `vulkan.nrqba` | `nirqoba_graphics.vulkan` | Explicit Vulkan backend facade: backend name, compiled-in probe, instance creation. This is the only backend-specific public module. |
| `buffer.nrqba` | `nirqoba_graphics.buffer` | Buffer descriptors and the buffer module version. |
| `texture.nrqba` | `nirqoba_graphics.texture` | Image, view, sampler, texture, pixel conversion, and sampler defaults. |
| `shader.nrqba` | `nirqoba_graphics.shader` | Shader, layout, binding, pipeline descriptor, cache, and pipeline aliases and helpers. |
| `mesh.nrqba` | `nirqoba_graphics.mesh` | Vertex layouts, mesh creation, and the unit quad helper. |
| `material.nrqba` | `nirqoba_graphics.material` | Material parameters and material creation. |
| `compute.nrqba` | `nirqoba_graphics.compute` | Compute descriptor helpers, pipelines, dispatch, barriers, and storage readback. |
| `math.nrqba` | `nirqoba_graphics.math` | Cameras, transforms, quaternions, and `math3d` wrappers. |
| `surface.nrqba` | `nirqoba_graphics.surface` | Swapchain defaults and surface/frame aliases. |
| `internal.nrqba`, `internal/*.nrqba` | `nirqoba_graphics.internal` (private) | Backend, synchronization, and platform internals. Not a public API and carries no compatibility promise. |

`Nirqoba.toml` at the repository root declares package `nirqoba_graphics`
version `0.1.0`, the root library file, dependencies on `vulkan`, `win32`, and
`image`, and the Windows link libraries listed above.

## Setting up a development checkout

The checkout expects the shared SDK libraries as siblings under `lib/`. In this
repository they are local junctions created by the setup script and ignored by
git; an installed SDK provides real directories in the same layout.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup-dev-deps.ps1 `
    -CoreRoot "D:\Actual Project Files\Project Nirqoba"
```

The script creates `lib/vulkan`, `lib/win32`, and `lib/std` pointing at the
same-named directories in the core Nirqoba repository. `-CoreRoot` defaults to
that path; pass your own core checkout if it differs. Existing links are left
alone. The junctions are never committed.

The core repository supplies the compiler and shared libraries. Do not modify
the core repository to work on graphics code; only the compiler prerequisite
listed above is required.

## Using the package from an application

Declare the package as a dependency and pin the release the application was
written against. The examples in this repository use a path dependency while
developing against a checkout:

```toml
[package]
name = "my_renderer"
version = "0.1.0"
authors = ["Your Name"]

[bin]
name = "my_renderer"
path = "src/main.nrqba"

[dependencies]
nirqoba_graphics = { path = "../Nirqoba Graphics" }
win32 = { path = "../Nirqoba Graphics/lib/win32" }
vulkan = { path = "../Nirqoba Graphics/lib/vulkan" }

[build]
link_libs = ["vulkan-1", "user32", "kernel32", "gdi32", "winmm", "nirqoba_image"]
```

In an installed SDK, a distributor supplies the graphics package and its
dependencies in the standard SDK layout and pins the compatible `0.1.0`
release in the compiler/runtime distribution. Applications then list
`nirqoba_graphics` like any other SDK package. Do not copy `lib/nirqoba_graphics`
into an application or fork the shared loaders and window code into it.

### Importing modules

Import the root for the full API, or import only the subsystems an application
uses. Every module loads independently; there is no package-level `init()` and
an import never loads a driver, opens a window, or allocates a GPU resource.

```nirqoba
import nirqoba_graphics as gfx;              // full root API
import nirqoba_graphics.render as ngr;       // rendering helpers
import nirqoba_graphics.compute as gcompute; // compute helpers
import nirqoba_graphics.vulkan as vk;        // explicit Vulkan backend facade
```

Only the imported modules and their transitive dependencies compile into the
program. A program that imports no graphics module does not link Vulkan or
acquire any graphics dependency; a graphics-free SDK install omits the package,
so such a program builds and runs without graphics files present.

Submodules are thin facades over the root, not separate implementations. They
alias handle and value types and wrap selected helper functions. Two language
rules matter in practice:

- A type alias does not forward static methods. Use the root class to create
  instances and other owning objects: `gfx.Instance.create()`,
  `gfx.RenderGraph.create()`, `gfx.Mesh.create(...)`,
  `gfx.Mesh.create_indexed(...)`, `gfx.Material.create(...)`, and
  `gfx.Material.create_textured(...)`.
- A type alias does not forward enum variants. Refer to variants through the
  root import, for example `gfx.ErrorKind.Unsupported`,
  `gfx.BufferKind.Storage`, or `gfx.ImageFormat.Rgba8Unorm`.

In practice, import `nirqoba_graphics as gfx` and add submodule imports when
the short wrappers (`ngr.default_render_pass_desc()`,
`gcompute.create_storage_buffer(...)`) make the code clearer. Do not import
`nirqoba_graphics.internal` or files under `lib/nirqoba_graphics/internal/`.

### Graphics-free installs and linking

- A standard SDK/installer includes `nirqoba_graphics` as an independently
  versioned first-party package.
- An optional graphics-free installation omits the package and its graphics
  link libraries. Programs that never import a graphics module need nothing
  from it.
- Applications that import a graphics module link the package once; the
  library's manifest supplies its dependencies. The validated Windows link
  list is `vulkan-1`, `user32`, `kernel32`, `gdi32`, `winmm`, and
  `nirqoba_image`.
- Keep the application on the pinned compatible release. The compiler does not
  substitute the latest release on its own.

## Building, testing, and running

Run the full test suite from the repository root with the Nirqoba compiler
from the core checkout (adjust the compiler path to your toolchain):

```powershell
& "D:\Actual Project Files\Project Nirqoba\build\msvc-dev\bin\nirqoba.exe" test --no-warnings
```

The committed suite contains 31 tests: 24 exercise the real Vulkan backend on
hardware (lifecycle, resources, pipelines, command recording, swapchain, render
targets, scene rendering, compute, texture utilities, reuse, benchmarks,
fixtures, and stress), and 7 are CPU-only: the four package-import tests, the
camera math and render-graph tests, and the deterministic `BackendKind.Test`
suite (`test_backend.nrqba`), which validates arguments, state, and accounting
on the CPU and never executes GPU work. `tools/make_spirv.py` regenerates the
committed shader fixtures; it is a test-asset generator, not a supported
shader compiler, and Python is not needed to build or run the tests.

Build and run an example from its own directory. Shader paths inside the
examples are relative to that directory, and the example executables are
build outputs ignored by git.

```powershell
cd examples/rotating_cube
& "D:\Actual Project Files\Project Nirqoba\build\msvc-dev\bin\nirqoba.exe" build --no-warnings
.\rotating_cube.exe --frames=3

cd ../2d_sprites
& "D:\Actual Project Files\Project Nirqoba\build\msvc-dev\bin\nirqoba.exe" build --no-warnings
.\sprites_2d.exe --frames=3
```

Both examples open a real Win32 window with a Vulkan swapchain and print
`presented frames:` followed by the count. With `--frames=N` they present `N`
frames and exit with code 0 when all were presented, which makes them usable as
smoke tests. Without the flag they animate until the window is closed. Resize
and minimize are handled by recreating the swapchain; the cube example rebuilds
its depth attachment on recreation.

## Examples

| Example | What it demonstrates |
| --- | --- |
| `examples/2d_sprites` | Minimal 2D workflow: window, surface, swapchain, shared unit quad mesh, 8x8 procedural checker texture, combined image sampler, 80-byte sprite push constants (`mat4` transform and `vec4` tint), and four tinted sprites animated with `quad_2d_matrix` and `sprite_write_push_constants`. No depth attachment. |
| `examples/rotating_cube` | 3D workflow: 24-vertex/36-index cube, 64x64 procedural checker texture, 128-byte push constants (`mvp` and `model`), Depth32Float attachment with depth-tested rendering, indexed draw, and recreation of both swapchain and depth resources. |

Both examples draw into the swapchain directly. Swapchain images are not
readable through the public API; offscreen rendering and pixel readback are
covered in `docs/guides.md` and the tests.

## Where to go next

- `docs/api-reference.md` - complete public API by subsystem.
- `docs/guides.md` - shader, buffer, texture, rendering, compute, timer, and
  lifetime guides.
- `docs/limitations.md` - unsupported capabilities and unresolved requirements.
- `docs/architecture.md` - design decisions and package internals.
- `docs/validation.md` - tests, hardware, benchmarks, and what was verified.
