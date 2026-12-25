# Platform support

## Validated platform

| Item | Status |
| --- | --- |
| Windows x64 | Validated on real hardware (see `docs/validation.md`) |
| Vulkan loader `vulkan-1.dll` | Required for the Vulkan backend; loaded lazily on first instance creation |
| `VK_KHR_surface` + `VK_KHR_win32_surface` | Enabled when the instance reports them; required for window presentation and `Instance.create_surface` |
| Offscreen rendering and compute | Platform-independent; needs only a Vulkan device, no window system |
| Linux (X11, XCB, Wayland) | Not implemented and not validated. Requirements are described below |

Windows x64 with Vulkan is the only validated target of this release. No other
platform is built, tested, or claimed to work.

## Platform boundary

All window-system knowledge is isolated in one private module,
`lib/nirqoba_graphics/internal/platform.nrqba`. It imports `win32_vulkan` from
the shared SDK and exposes four helpers to the rest of the library:

- `platform_has_native_surfaces()` - whether this build can create native
  window surfaces at all (offscreen work never depends on it).
- `platform_name()` - short diagnostic name of the platform.
- `native_surface_extension_name()` - the Vulkan instance extension a native
  surface needs in addition to `VK_KHR_surface`.
- `create_native_surface(instance, native_handle, out_surface)` - creates a
  `VkSurfaceKHR` from an opaque non-null handle.

No public module names a native window-system type. `Instance.create_surface`
takes a `ptr void` native handle; on Windows that handle is the window's
`HWND` created by the SDK `win32` package. The public `surface` submodule only
re-exports `Surface` and lifecycle helpers.

Platform-specific code audit:

| Location | Platform-specific content |
| --- | --- |
| `internal/platform.nrqba` | Only file that imports `win32_vulkan`; names the native surface extension and converts the opaque handle to a surface |
| `internal/vk_ext.nrqba` | Defines the extension name string constant `GFX_VK_EXT_WIN32_SURFACE` alongside the other Vulkan constants; no OS calls |
| `internal.nrqba` | Platform-neutral Vulkan code. It asks the platform module for the extension name, enables it when the instance reports it, and calls `create_native_surface`. Instance creation checks `platform_has_native_surfaces()`. Swapchain code uses only generic Vulkan WSI surface queries (capabilities, formats, present modes) |
| `graphics.nrqba` | No platform headers, types, or calls. Native handles cross the API only as `ptr void` |
| Public submodules (`core`, `render`, `vulkan`, `buffer`, `texture`, `shader`, `mesh`, `material`, `compute`, `math`, `surface`) | No platform-specific code |
| `Nirqoba.toml` | Link libraries for the validated Windows build: `vulkan-1`, `user32`, `kernel32`, `gdi32`, `winmm`, `nirqoba_image` |
| Shared SDK (`lib/win32`, `lib/vulkan`) | Window creation and the `VK_KHR_win32_surface` binding stay in the SDK; the graphics library reuses them rather than duplicating loaders or windowing |

The surface extensions are optional at instance creation. When the instance
does not report `VK_KHR_surface` or the platform's native surface extension,
the instance still works for offscreen rendering and `create_surface` reports
`ExtensionUnavailable`. A null native handle reports `InvalidArgument`; the
`Null` test backend reports `Unsupported`.

## Linux integration requirements

Linux is not implemented in this release. The following are the requirements
a future implementation must meet before any Linux claim is made; none of the
items below have been built or tested on this machine.

- **Vulkan loader**: `libvulkan.so.1` loaded lazily through the shared
  `vulkan` package, with the same entry-point checks used on Windows.
- **Surface extensions**: `VK_KHR_surface` plus one of
  `VK_KHR_xlib_surface` (link `libX11`), `VK_KHR_xcb_surface` (link `libxcb`),
  or `VK_KHR_wayland_surface` (link `wayland-client`). The exact set available
  must be probed at instance creation as extension availability, not assumed.
- **Surface creation entry points**: `vkCreateXlibSurfaceKHR`,
  `vkCreateXcbSurfaceKHR`, or `vkCreateWaylandSurfaceKHR`, declared with
  `@repr(C)` create-info structs in a private binding layer. A single opaque
  `ptr void` native handle is enough for X11/XCB (the window ID). Wayland needs
  both a `wl_display` and a `wl_surface`, so the platform helper must be able
  to accept both (for example a platform-internal entry point called by an
  instance accessor that is only exposed on Wayland builds).
- **Link libraries**: replace the Windows link list in `Nirqoba.toml` with
  the Vulkan loader and the chosen window-system libraries; no Win32 library
  may remain in a Linux build.
- **Swapchain behavior**: X11/XCB and Wayland surfaces often report an
  undefined current extent (`0xFFFFFFFF`). The swapchain code already falls
  back to the requested width/height when the surface extent is undefined, and
  FIFO is the only requested present mode, so no present-mode extension work
  is required for the MVP.
- **Selection at compile time**: add a sibling platform implementation file
  and point the single import in `internal/platform.nrqba` at it, or use a
  compiler-provided platform selector once the toolchain defines one. No
  runtime platform switch is needed or wanted.
- **Validation on real hardware**: a Linux machine with a Vulkan driver,
  the chosen window system, and a test windowing binding must pass equivalents
  of `tests/lifecycle_surface.nrqba` (window-backed surface creation, null
  handle rejection, extension-missing behavior) and the presentation tests
  (`tests/rendering_lifecycle.nrqba` swapchain and resize coverage) before
  `docs/validation.md` lists Linux as validated. Until then Linux remains
  unvalidated and unsupported.

## Adding a platform

1. Add or reuse native surface bindings in the shared SDK (layouts, function
   pointers, extension names) without duplicating the Vulkan loader.
2. Add a sibling platform implementation exposing the four helpers above, and
   make `internal/platform.nrqba` select it at compile time.
3. Update `Nirqoba.toml` link libraries for the target and remove ones that
   do not belong to it.
4. Run the full test suite on that platform and record the machine, driver,
   and any limitations in `docs/validation.md`; only then update the
   validated-platform table in this file.
