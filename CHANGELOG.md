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
- Shader modules (`Shader`) loading SPIR-V from a file or memory after
  validating the header, length, endianness, and entry-point interface;
  `ShaderStage` (vertex, fragment, compute). Unreadable, truncated, or invalid
  SPIR-V yields an invalid handle with `ShaderLoadFailed`; a stage that does
  not match the module's execution model reports `InvalidArgument`.
- Bind group layouts and descriptor bindings: `DescriptorKind`,
  `DescriptorBindingDesc`, `BindGroupLayoutDesc`, `empty_bind_group_layout_desc`,
  `bind_group_layout_add_binding`, and `Device.create_bind_group_layout`.
- Pipeline layouts (`PipelineLayout`) with up to three descriptor set layouts
  and a validated push-constant range: `create_pipeline_layout` and the
  `_1`/`_2`/`_3` set variants.
- Bind groups (`BindGroup`) allocated from a pipeline layout set index:
  `update_buffer`, `update_image`, `update_sampler`, `update_image_sampler`,
  `is_complete`, and `set_index`; stale or mismatched layout serials are
  rejected with `InvalidArgument`.
- Pipeline descriptions: `PrimitiveTopology`, `CullMode`, `FrontFace`,
  `VertexFormat`, `VertexBindingDesc`, `VertexAttributeDesc`, `PipelineDesc`,
  `default_pipeline_desc`, `vertex_binding_desc`, `vertex_attribute_desc`,
  `pipeline_desc_add_vertex_binding`, and `pipeline_desc_add_vertex_attribute`.
- Graphics pipeline creation (`Pipeline`) with a transient cache for uncached
  creation, optional serialized `PipelineCache` (`create_pipeline_cache`,
  `load_pipeline_cache`, `save`, `size`), vertex input, push-constant, and depth
  state validation; failures report `PipelineCreationFailed` or the specific
  `ErrorKind` and leave an invalid handle. `Pipeline.is_cached()` reports
  whether a cache was supplied, not a guaranteed cache hit.
- `CommandEncoder` and `IndexType`: render pass begin/end (color or
  color+depth, with `RenderPassDesc` and `default_render_pass_desc`), pipeline
  and bind group binding (before or after the pipeline), vertex/index buffer
  binding, viewport/scissor, push constants, non-indexed and indexed draws,
  `end`, `submit`, `wait`, `submit_and_wait`, and `destroy`. Command recording
  validates ordering, attachment formats, bound resources, buffer ranges, and
  the per-encoder pass limit with structured errors; submission is fence-tracked
  and image layouts are applied only after verified completion.
- Destroy-after-device-teardown safety: native release for shaders, layouts,
  bind groups, caches, pipelines, and buffer unmapping is skipped once their
  device has been destroyed, so cleanup order cannot call into a dead device.
- Public submodule `nirqoba_graphics.render` (module version 2) and
  `nirqoba_graphics.shader` (module version 3) expose the Phase 4 types and
  helpers alongside the existing aliases.
- Phase 4 tests: shader validation, bind group and pipeline creation/binding,
  and `commands_draw.nrqba` covering recorded clear/draw/indexed draws,
  viewport/scissor, uniforms, push constants, textures, depth, validation
  errors, multiple passes, deferred destroy, and device teardown with live
  encoders on real Vulkan hardware.
