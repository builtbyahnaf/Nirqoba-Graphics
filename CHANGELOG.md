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
- Public `Instance`, `Adapter`, `Device`, `Queue`, and `Surface` handles with
  explicit `destroy()` and automatic scope cleanup in reverse creation order.
- Backend selection: `Auto` resolves to Vulkan, an explicit `Null` instance
  reports zero adapters and structured `AdapterUnavailable`/`Unsupported`
  errors without loading a driver.
- Physical adapter enumeration with vendor/device identity, adapter type, API
  and driver versions, memory heap count and total memory, queue capability
  flags, and stable selection preferring discrete then integrated GPUs.
- Device creation with graphics/compute/transfer queue selection, capability
  discovery (API level, push constants, 2D image limit, color attachments,
  compute, sampled images, depth, swapchain, timeline semaphores), and
  `wait_idle()`.
- Structured `GraphicsError` mapping for instance, adapter, device, and surface
  creation failures, with rollback of partially created native objects.
- Win32 surface creation integrated through the existing `win32.vulkan`
  binding while window creation stays in `win32`.
- Lifecycle tests covering enumeration, selection, device/queue creation,
  surface creation from a hidden window, invalid handles, repeated
  initialization, and idempotent teardown.
- GPU resource abstractions: `BufferKind`, `ImageFormat`, `Filter`,
  `AddressMode`, `BufferDesc`, `ImageDesc`, `SamplerDesc`, `ResourceStats`,
  and descriptor helpers (`buffer_desc`, `image_desc`, `sampler_desc`,
  `default_sampler_desc`, `empty_resource_stats`).
- GPU buffers (`Buffer`): vertex, index, uniform, storage, and staging kinds;
  explicit host-visible or device-local requests resolved through Vulkan
  memory-type selection; allocation size/alignment taken from the driver's
  memory requirements; mapping/unmapping of coherent host-visible memory;
  `write`/`read` while mapped, synchronous `upload`/`download` (direct host
  copy when the selected memory is host visible, otherwise a staged transfer),
  and fence-tracked `upload_async`.
- GPU images (`Image`), image views (`ImageView`), and samplers (`Sampler`):
  RGBA8/BGRA8 unorm and sRGB, RGBA32Float, and Depth32Float formats; mip-level
  metadata; device-local optimal-tiling images; base-mip `upload`/`readback`
  through staged buffer transfers; sampled image views with format/usage
  validation; nearest/linear filtering with repeat, mirrored-repeat,
  clamp-to-edge, and clamp-to-border addressing. Anisotropic filtering is
  explicitly reported as `Unsupported` until device feature enablement is
  implemented.
- Deferred GPU resource destruction: one-time transfer command buffers and
  staging allocations are fence-tracked; destroying a resource with unfinished
  work invalidates its handle immediately and parks native objects until
  completion is verified. `Device.process_deferred()` reaps completed work
  non-blocking, `Device.flush_deferred()` waits for completion, and device
  teardown drains all pending and deferred work before destroying the device.
- `Device.resource_stats()` reporting live handles, allocation count, live
  bytes, deferred bytes, and cumulative allocated bytes, plus
  `Device.deferred_resource_count()`.
- Public submodules `nirqoba_graphics.buffer` and `nirqoba_graphics.texture`
  (module version 2) exposing type aliases and descriptor helpers for the new
  resource types.
- Resource tests covering buffers, images/views/samplers, deferred
  destruction, and the full error/lifetime contract on real Vulkan hardware.
