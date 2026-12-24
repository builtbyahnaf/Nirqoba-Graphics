# Validation

## Current scope

Phase 2 validation covers package resolution and public module independence
(Phase 1) plus real Vulkan instance creation, adapter enumeration and
selection, device and queue creation, capability discovery, Win32 surface
creation, deterministic teardown, and structured error/rollback paths.

Validated toolchain and machine:

- Nirqoba development compiler built from `Project Nirqoba` at commit
  `895781af` (dotted package submodule import support).
- Windows x64.
- Vulkan 1.4.3 ICD on Intel(R) Iris(R) Xe Graphics (integrated GPU,
  vendor ID `0x8086`, device ID `0x46A8`, driver version `1661872`,
  1 memory heap totalling 8,445,489,152 bytes).
- Validation layers: not installed on this machine, so validation-layer runs
  are not claimed. The library currently creates instances with no layers
  enabled; layer support and validation-layer runs are tracked for Phase 8.

## Commands

```powershell
powershell -File scripts/setup-dev-deps.ps1 -CoreRoot "D:\Actual Project Files\Project Nirqoba"
& "D:\Actual Project Files\Project Nirqoba\build\msvc-dev\bin\nirqoba.exe" test --no-warnings
```

The suite is `tests/*.nrqba`; each program prints deterministic check results
and exits non-zero when a check fails.

## What the tests prove

Phase 1 (`imports_*.nrqba`):

- `import nirqoba_graphics as gfx;` resolves the root library entry.
- `import nirqoba_graphics.render as ngr;`, `.vulkan`, `.compute`, and other
  submodules resolve only the named submodule and its transitive root import.
- Root and submodule types are identical (`gfx.GraphicsError` and
  `ncore.GraphicsError` unify in function signatures).
- Package-level helpers are pure: version, backend description, capability
  defaults, and error naming do not touch the OS or GPU.
- Unimported sibling submodules are never parsed or loaded (compiler-level
  fixture `dotted_package_imports` in the core repository).

Phase 2 (`lifecycle_*.nrqba`):

- `Instance.create()` loads the Vulkan loader lazily, creates a Vulkan
  instance, and enumerates physical adapters; `adapter_info()` reports a
  non-empty device name, vendor ID, graphics capability, heap count, and
  memory size.
- `request_adapter()` / `select_adapter()` return valid adapters; an
  out-of-range index fails with `InvalidArgument`; `destroy()` is idempotent.
- `BackendKind.Null` creates a valid driver-free instance with zero adapters;
  adapter requests fail with `AdapterUnavailable` and surface creation fails
  with `Unsupported`.
- `Device` creation succeeds through the public API; `info()` and
  `capabilities()` agree; on the validated Intel adapter the device reports
  API 1.4, push-constant limit 256, 2D image limit 16384, 8 color attachments,
  and compute, sampled-image, depth, swapchain, and timeline-semaphore support.
- Graphics, compute, and transfer queue handles are valid with kind and
  family-index reporting (`0` for all three on the validated adapter).
- `wait_idle()` succeeds on a live device and fails with `InvalidState` after
  `destroy()`.
- `Instance.create_surface` creates a real surface from a hidden `win32`
  window; a null native handle fails with `InvalidArgument`; surface and
  handle destruction are idempotent and safe to repeat.
- Invalid parent handles (`Null` adapter -> device, invalid device -> queue)
  report structured errors without calling into the backend.
- Eight repeated nested scope cycles (instance -> adapter -> device -> queue
  released automatically by `Drop`) and two explicit device
  create/destroy cycles (including clamped queue priorities) complete without
  crashes or heap errors.

## Known limitations at this phase

- No GPU resources, shaders, pipelines, swapchains, or rendering exist yet;
  memory sizes and capabilities are metadata only.
- Swapchain creation is not exercised until Phase 5, although device extension
  discovery and enablement are implemented and the validated adapter reports
  support.
- Validation layers were unavailable on the validation machine; no
  validation-layer run has been performed.
