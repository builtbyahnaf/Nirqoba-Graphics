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
