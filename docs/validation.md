# Validation

## Current scope

Phase 2 validation covers package resolution and public module independence
(Phase 1) plus real Vulkan instance creation, adapter enumeration and
selection, device and queue creation, capability discovery, Win32 surface
creation, deterministic teardown, and structured error/rollback paths.

Phase 3 validation adds real GPU buffer allocation, mapping, and transfers;
image and depth-format allocation with base-mip upload/readback; image views;
samplers; fence-tracked deferred destruction (including scope `Drop` and
device teardown draining); resource statistics; and the full resource error
contract.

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

Phase 3 (`resources_*.nrqba`):

- `resources_buffer.nrqba`: every buffer kind allocates on the real device;
  size, alignment, memory type, and host-visible/device-local flags report
  the driver's actual memory properties; mapping, writing, reading, upload and
  download round-trip byte-exact patterns; idempotent mapping, re-mapping
  after unmap, and teardown behave; allocation counts and byte stats match.
- `resources_image_sampler.nrqba`: RGBA8 4x4 mip-3 and Depth32Float and
  RGBA32Float images create, upload, and read back byte-exact; views report
  matching dimensions and format; invalid descriptors (zero/negative/too many
  mips, beyond `max_image_dimension_2d`) are rejected with the right
  `ErrorKind` and leave accounting unchanged; sampler defaults and custom
  descriptors are stored; anisotropic requests report `Unsupported`; scope
  cleanup releases views before images.
- `resources_deferred.nrqba`: `upload_async` on device-local-requested buffers
  is fence-tracked; destroying a buffer while pending invalidates the handle
  and parks its bytes (`deferred_bytes`, `deferred_resource_count`); after
  `wait_idle`, a non-blocking `process_deferred()` reaps the pending work and
  releases the parked objects; `flush_deferred()` waits and releases several
  parked resources; explicitly host-visible async uploads complete without
  deferred work; scope `Drop` parks pending buffers; device teardown drains
  pending and deferred work and post-teardown queries report zeroed stats and
  `InvalidState` errors.
- `resources_errors.nrqba`: null devices reject resource creation with
  `InvalidState` and zeroed stats; zero-size buffers and invalid image
  descriptors report `InvalidArgument`; unmapped write/read report
  `InvalidState`; zero-size, null-data, and out-of-range accesses report
  `InvalidArgument`; a successful write resets the stored error; upload size
  and null checks; destroyed buffers/images report `InvalidState` on every
  operation and `create_view` from a destroyed image yields an invalid view;
  device teardown invalidates subsequent creations and deferred calls.

Hardware note (validated Intel Iris Xe, UMA): all buffer kinds selected memory
type index `1`, which is both `DEVICE_LOCAL` and `HOST_VISIBLE` (and coherent).
Mapping and host access therefore use the direct path on this adapter, and the
non-host-visible `Unsupported` branches (`map`/`write`/`read`) and the synced
staged path for device-local buffers are not exercised on this machine. Staged
GPU transfers are exercised on hardware via images and `upload_async`.

## Known limitations at this phase

- Sampler anisotropic filtering returns `Unsupported`; device feature
  enablement is not implemented yet.
- Image upload/readback cover the base mip level only; textures have no
  sampler binding yet and no shaders, pipelines, swapchains, or rendering.
- Buffer and image memory is one allocation per resource (no sub-allocation).
- Deferred tracking holds at most 64 parked resources and 16 pending
  transfers; when the deferred table is full the device flushes before parking.
- Swapchain creation is not exercised until Phase 5, although device extension
  discovery and enablement are implemented and the validated adapter reports
  support.
- Validation layers were unavailable on the validation machine; no
  validation-layer run has been performed.
