# Changelog

All notable changes to Nirqoba Graphics are documented in this file. The library
uses its own release version, independent of the Nirqoba compiler version.

## [Unreleased]

### Added

- Internal GPU memory pool allocator: buffers and images are suballocated from
  per-memory-type blocks with driver-driven alignment, best-fit placement,
  coalesced free ranges, persistent mapping for host-visible blocks, dedicated
  allocations for large resources, and block reuse/trimming. `ResourceStats`
  semantics are unchanged.
- Budget-aware block creation: the preferred block size is checked against the
  effective policy budget and the memory heap size. Under pressure the allocator
  releases empty pooled blocks and retries; a pooled request that still does not
  fit the preferred block size falls back to the smallest page-aligned block
  that satisfies it.
- Public memory policy and statistics API: `MemoryPolicy`, `MemoryStats`,
  `default_memory_policy()`, `empty_memory_stats()`, the
  `GFX_MEMORY_DEFAULT_*` / `GFX_MEMORY_MIN_BLOCK_BYTES` constants, and
  `Device.memory_policy()`, `set_memory_policy()`, `memory_stats()`, and
  `trim_memory()`. Policy updates are validated and apply to future blocks;
  trimming releases every empty pooled block and returns the released bytes.
- Explicit `BufferKind.Readback` buffer kind with `readback_buffer_desc(size)`
  and `create_readback_buffer(device, size)` helpers (and a
  `buffer` submodule `readback_buffer_desc` re-export, buffer module version 3).
  Readback buffers always request coherent host-visible transfer-destination
  memory.
- More image formats (`R8Unorm`, `Rg8Unorm`, `Rgba16Float`, `R32Float`,
  `R32Uint`) with format-feature discovery: `FormatSupport`,
  `empty_format_support()`, `Device.format_support(format)`, and
  `image_format_bytes_per_pixel(format)` (1, 2, 8, 16, or 4 bytes per pixel).
- Explicit image usage: `ImageDesc.usage`, the `GFX_IMAGE_USAGE_*` constants,
  `image_desc_with_usage(...)`, and `Image.usage()`. Unknown bits and class
  mismatches are `InvalidArgument`; usage the device format does not support
  (queried from `vkGetPhysicalDeviceFormatProperties`) is `Unsupported`. The
  test backend uses a deterministic feature table.
- Depth/stencil formats and aspect views: `ImageFormat.Depth24UnormStencil8`
  and `ImageFormat.Depth32FloatStencil8`, `ImageAspect`, `FormatSupport.has_stencil`,
  `image_format_is_depth`/`image_format_has_stencil`,
  `Image.create_aspect_view`, and `ImageView.aspect()`. Image views validate
  the selected aspect against the format class (color, depth-only, combined).
  `PipelineDesc.depth_format` and `Pipeline.depth_format()` select and report
  the depth attachment format; render passes, framebuffers, and the render
  pass cache use the actual depth format, combined formats mirror depth
  load/store ops for stencil, and the encoder rejects bind-pipeline depth
  format mismatches and depth attachment views that do not cover the format's
  full aspect. `RenderTargetDesc.depth_format` accepts the combined formats,
  and render graph depth resources accept any depth-class format.

### Fixed

- Dedicated allocations no longer fail to place their resource. Dedicated
  blocks hold one allocation at offset 0 and are released as soon as that
  allocation is freed.

## [0.1.0] - 2026-12-25

First release candidate of Nirqoba Graphics. It is validated on Windows x64
against real Vulkan hardware (one Intel Iris Xe adapter); Linux and other
platforms are not implemented, and no Vulkan validation-layer run has been
performed. `docs/limitations.md` lists every unsupported or unverified area and
`docs/validation.md` records the tests, hardware, and benchmark baselines.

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
- Private platform boundary module (`internal/platform.nrqba`): native
  window-system surface creation, the native surface extension name, and
  platform capability queries are isolated behind one private module, so no
  public module or shared internal module names a native window-system type.
  `Instance.create_surface` keeps its opaque `ptr void` native handle and
  reports `Unsupported` when the platform has no native-surface support.
  New `docs/platform-support.md` documents the validated platform (Windows
  x64), the audit of platform-specific code, the Linux X11/XCB/Wayland
  integration requirements (not implemented or validated), and how to add a
  platform.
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
- Presentation abstraction: `PresentMode` (FIFO, Immediate, Mailbox),
  `SwapchainDesc` (width, height, present mode, frames in flight),
  `default_swapchain_desc`, `Device.create_swapchain`, and the `Swapchain`
  handle (`width`, `height`, `format`, `present_mode`, `image_count`,
  `frames_in_flight`, `is_minimized`, `recreate`, `acquire_frame`, `destroy`).
  FIFO is the only implemented present mode; Immediate and Mailbox are
  rejected at creation with `Unsupported`. Invalid extents, frame counts, and
  dead devices/surfaces are rejected with structured errors, and rejected
  swapchains reject later `recreate`/`acquire_frame` calls with `InvalidState`.
- Swapchain and frame lifecycle: `Frame` handles from `acquire_frame()` carry
  the acquired image index and extent; `CommandEncoder.begin_render_pass_frame`
  and `begin_render_pass_frame_with_depth` record directly into the acquired
  swapchain image; `Frame.present`, `Frame.destroy`, and scope `Drop` hand the
  image to the presentation engine (an acquired frame that was never submitted
  or presented is presented implicitly on destroy/drop so semaphores stay
  consistent). Multiple frames may be in flight up to the configured frame
  count. Presenting before the bound encoder has submitted is rejected with
  `InvalidState` while the frame stays usable; a second encoder cannot take
  over a frame owned by another encoder. Minimized swapchains report
  `is_minimized()`, invalidate their images and extent, and fail
  `acquire_frame` with `SwapchainOutOfDate`. `recreate` waits for the device,
  rebuilds the native swapchain and image views, and replaces per-slot and
  per-image semaphores/fences so abandoned frames cannot leave signaled binary
  semaphores behind. Every recreation advances a generation; frames acquired
  before it report `is_valid() == false` and reject `present`, and encoders
  bound to them reject submission with `InvalidState`.
- Textured and depth-tested frame rendering: `Device.create_texture`,
  `Texture` (`upload`, `bind`, `width`, `height`, `format`, `destroy`), and
  `texture.depth_image_desc` pair an uploaded image, its view, and a sampler
  for combined-image-sampler bindings. Frame render passes validate depth-view
  format/extent and pass depth usage against the entry point, and pipelines
  using depth cannot bind in a color-only pass. Encoder bind order supports
  descriptor sets before the pipeline (with serial validation) or after it.
- First public 3D workflow example: `examples/rotating_cube` renders a
  checker-textured, depth-tested indexed cube through the public API using
  `math3d.perspective_vk`, push constants (MVP and model matrices), and
  committed SPIR-V shaders; run with `--frames=N` to render and present N
  frames and exit.
- Phase 5 validation: `tests/rendering_lifecycle.nrqba` exercises swapchain
  description validation and rejection, a full clear-and-present loop across
  in-flight slots, encoder-less and multi-frame acquisition, implicit
  presentation, frame/encoder error paths, stale frames across recreation,
  same-size/invalid/resized/window-resize recreation, minimize and restore,
  the complete textured depth-tested cube workflow (including depth rebuild
  after resize), texture upload/bind validation, destroyed-swapchain behavior,
  and ordered shutdown on real Vulkan hardware.
- Public submodule `nirqoba_graphics.render`, `nirqoba_graphics.surface`, and
  `nirqoba_graphics.texture` are now module version 3, adding the Phase 5
  swapchain, frame, render-pass, and texture types and helpers.
- Camera and transform math layered on the shared `math3d` package: `Quat`
  (identity, axis-angle, Hamilton product, conjugate, normalize, vector
  rotation, rotation matrix), `Transform` (position, rotation, scale; TRS
  matrix, point/direction transforms, parent/child composition), and `Camera`
  (perspective and orthographic look-at constructors, `camera_view`,
  `camera_projection`, `camera_view_projection`, `camera_is_valid`, plus
  `mat4_ortho_vk` for Y-down Vulkan clip space). `nirqoba_graphics.math` is now
  module version 2 and re-exports the `math3d` vector/matrix helpers together
  with the new quaternion, transform, and camera helpers.
- Reusable offscreen render targets: `RenderTargetDesc`,
  `default_render_target_desc`, `render_target_desc`,
  `Device.create_render_target`, and `Device.create_render_target_with_sampler`.
  A `RenderTarget` owns a color image/view, an optional Depth32Float
  image/view, and a sampler behind one handle. Creation validates extent,
  formats, and the sampler, and rolls back every partially created object
  immediately on failure so no live resource or byte remains. The cumulative
  `allocation_count`/`total_allocated_bytes` counters record an attachment that
  was genuinely allocated before a later step failed.
  `CommandEncoder.begin_render_target_pass(target, desc)` renders into the
  target's embedded attachments after checking that `desc.use_depth` matches
  `target.has_depth()`. `upload_color`, `read_color`, `read_depth`, and
  `bind_color_texture` upload pixels, copy color or Depth32Float data back to
  host memory, and expose the color attachment through a combined image
  sampler. Destroying a target releases its images, views, and sampler
  immediately when no transfer work is pending; destroyed handles reject
  later operations and pass recording with `InvalidState`.
- `nirqoba_graphics.render` is now module version 4 and re-exports
  `RenderTarget`, `RenderTargetDesc`, `default_render_target_desc`, and
  `render_target_desc`.
- Phase 6 render-target validation: `tests/render_target.nrqba` covers
  descriptor defaults and rejections, rollback on failed creation (including
  unsupported anisotropy after the color attachment has been allocated),
  clear-only color and depth readback, byte-count validation, depth-tested
  draws, sampling a completed target into a second color-only target,
  destroyed-handle behavior, and exact resource accounting on real Vulkan
  hardware.
- CPU-only render graph planner: `GraphResourceKind` (Color, Depth, Texture),
  `GraphImageLayout` (Undefined, ColorAttachment, DepthAttachment, ShaderRead),
  `GraphResourceDesc`, `GraphPassDesc`, `GraphTransition`,
  `graph_resource_desc`, `graph_pass_desc`, and the pass-description mutators
  `graph_pass_desc_set_color`, `graph_pass_desc_set_depth`,
  `graph_pass_desc_add_read`, and `graph_pass_desc_add_dependency`.
  `RenderGraph.create()` needs no device. A graph holds up to 32 resources and
  32 passes, each pass with up to 8 sampled reads and 8 explicit dependencies.
  `add_resource`/`add_color_resource`/`add_depth_resource`/`add_texture_resource`
  and `add_pass` validate declarations and report `InvalidArgument`,
  `Unsupported` at capacity, or `InvalidState` after destroy. `compile()`
  derives write-after-write, write-after-read, and read-after-write dependencies
  per Color/Depth resource (Texture resources are external inputs), reports
  read-before-write hazards and dependency cycles as `InvalidState` and explicit
  references to missing passes as `InvalidArgument`, and produces a
  deterministic lowest-ready-pass topological order, per-pass direct dependency
  lists, and an image-layout transition plan in execution order. `execution_order`,
  `pass_dependency_count`, `pass_dependency`, `transition_count`, and
  `transition` expose the compiled plan. Declaring a resource or pass after a
  successful compile invalidates the plan until `compile()` runs again; a failed
  declaration leaves the compiled plan intact. This is a planner only: it
  records no GPU commands, executes nothing, and performs no transient-resource
  aliasing.
- `nirqoba_graphics.render` is now module version 5 and re-exports the render
  graph planner (`RenderGraph`, `GraphResourceKind`, `GraphImageLayout`,
  `GraphResourceDesc`, `GraphPassDesc`, `GraphTransition`) with
  `create_render_graph`, `graph_resource_desc`, `graph_pass_desc`,
  `graph_pass_desc_set_color`, and `graph_pass_desc_add_read` wrappers.
- Phase 6 render-graph validation: `tests/render_graph.nrqba` is a CPU-only test
  covering descriptor defaults and helper capacity, resource and pass
  declaration validation, resource/pass capacity limits, forward references,
  dependency derivation (WAW, WAR, RAW), texture inputs, read-before-write
  hazards, cycles, duplicate collapsing, deterministic ordering, transition
  planning and ordering, invalidation/recompilation, failure handling, and
  teardown.
- Vertex layout descriptions: `VertexLayoutDesc`,
  `default_vertex_layout_desc`, `vertex_format_size`,
  `vertex_layout_add_attribute`, and `vertex_layout_is_valid`, with presets
  `vertex_layout_position`, `vertex_layout_position_color`,
  `vertex_layout_position_uv`, and `vertex_layout_position_uv_normal`.
  `pipeline_desc_apply_vertex_layout` copies a layout's binding and
  attributes into a `PipelineDesc`.
- Mesh abstraction: `Mesh` (`Mesh.create` for non-indexed and
  `Mesh.create_indexed` for Uint16/Uint32 indexed geometry) owns host-visible
  vertex and index buffers, validates its inputs before allocating, rolls back
  on partial failure, and exposes `bind`, `draw`, `draw_instanced`, and
  geometry queries. `create_quad_mesh(device)` builds a unit-quad mesh.
- Material abstraction: `Material` (`Material.create` and
  `Material.create_textured`) owns a 32-byte uniform buffer, an RGBA8 albedo
  texture, sampler, bind group layout, pipeline layout (128-byte push constant
  range), and bind group. `Material.set_params` rewrites the uniform buffer
  and `Material.set_albedo` uploads new pixels; `Material.bind` binds the
  material's group at set 0, and `Material.create_pipeline` builds a
  graphics pipeline against that material's layout. Each material owns its
  layout, so a pipeline is only bindable with the material that created it.
- Material parameter packing: `MaterialParams` (`base_color`, `roughness`,
  `metallic`, `emissive`), `default_material_params`,
  `material_params_write`, `mat4_write`, and `vec4_write`.
- Scene and sprite draw helpers: `scene_mvp`,
  `scene_write_push_constants`, `scene_write_camera_model`,
  `quad_2d_matrix`, `sprite_write_push_constants`, and
  `draw_scene_mesh(encoder, pipeline, mesh, material, camera, model)`, which
  binds the material, mesh, and push constants and draws one instance.
- Built-in SPIR-V shaders assembled by `tools/make_spirv.py`:
  `tests/shaders/material.frag.spv` (albedo x base color, ambient 0.25 plus
  0.75 Lambert against a fixed light at +Z, additive emissive),
  `tests/shaders/sprite.vert.spv`, and `tests/shaders/sprite.frag.spv`
  (albedo x tint). Roughness and metallic are stored in the uniform buffer for
  custom shaders; the built-in shader does not use them.
- `nirqoba_graphics.mesh` and `nirqoba_graphics.material` are now module
  version 2 and re-export `Mesh`, `Material`, `MaterialParams`, the vertex
  layout helpers, and wrappers `create_quad_mesh`, `create_textured_material`,
  and `draw_scene_mesh`.
- Phase 6 mesh/material validation: `tests/mesh_material.nrqba` runs 199
  checks covering vertex layout helpers and pipeline application, parameter
  and matrix packing, mesh validation, rollback, and destruction, material
  validation, rollback, parameter and albedo updates, pipeline creation with
  shader-stage checks, offscreen scene rendering with lit, textured,
  emissive, indexed, instanced, and sprite draws, cross-material binding
  rejection, destroyed-handle behavior, and resource statistics.
- Phase 6 render graph and scene validation: `tests/scene_render.nrqba`
  runs 80 checks covering the compiled three-pass plan (rendered in planner
  order across three render targets with the planned layout transitions), a
  shared indexed mesh drawn by both a depth-tested material pipeline and a
  sprite pipeline, material parameter updates through an existing pipeline
  and bind group, a fullscreen composite sampling one target into another,
  pixel readbacks, planner accessors, and teardown resource statistics.
- Phase 7 compute pipeline foundation: `storage_buffer_desc(size)` and
  `create_storage_buffer(device, size)` for host-visible storage buffers;
  `Device.create_compute_pipeline(shader, layout)` and
  `create_compute_pipeline_cached(shader, layout, cache)` reusing the
  pipeline cache, with compute push-constant stage flags on pipeline layouts;
  `Pipeline.is_compute()`. The compute shader module
  `tests/shaders/compute_fill.spv` declares a storage-buffer runtime array at
  set 0 binding 0, one float push-constant addend, and local size 4x1x1.
  `nirqoba_graphics.compute` is now module version 2 and re-exports the
  buffer, shader, binding, pipeline, cache, and encoder types plus
  storage-buffer, bind-group-layout, plain compute pipeline, and cached
  compute pipeline wrappers. This milestone adds pipeline creation and
  descriptor setup only; dispatch, synchronization, and readback follow in a
  separate change.
- Phase 7 compute pipeline validation: `tests/compute_pipeline.nrqba` runs 117
  checks covering compute-stage detection, storage bind group and pipeline
  layout setup, host-visible storage buffer helpers, plain and cached compute
  pipeline creation, compute submodule wrappers, graphics/compute stage
  mismatch rejection in both directions, stale shader/layout/cache handles,
  resource statistics, dead-device helpers, and full teardown.
- Phase 7 compute dispatch and synchronization:
  `CommandEncoder.dispatch(x, y, z)` records `vkCmdDispatch` outside render
  passes after a valid compute pipeline and all of its complete, serial-matched
  descriptor sets are bound; `CommandEncoder.compute_barrier()` orders earlier
  compute writes before later compute reads and writes, and
  `compute_to_graphics_barrier()` makes compute writes visible to vertex and
  fragment shader reads. Compute pipelines bind, and accept bind groups and
  compute-stage push constants, outside render passes; graphics binding order
  inside render passes is unchanged. Dispatch rejects zero group counts,
  missing or incompatible sets, and graphics pipelines with `InvalidState` or
  `InvalidArgument`; barriers and dispatch are rejected inside render passes.
  New test shaders `compute_double.spv` (in-place storage-buffer doubling) and
  `storage.frag.spv` (fragment read of storage element 0) are assembled by
  `tools/make_spirv.py`. `nirqoba_graphics.compute` is now module version 3
  and adds `dispatch`, `compute_barrier`, `compute_to_graphics_barrier`, and
  `readback_storage_buffer` wrappers. Barrier correctness is verified by
  hardware results and invalid-command tests, not validation layers.
- Phase 7 compute dispatch validation: `tests/compute_dispatch.nrqba` runs 113
  checks covering compute recording order and validation errors, a fill
  dispatch followed by a doubling dispatch separated by a compute barrier, a
  compute-to-graphics barrier before a fragment shader reads element 0 of the
  same storage buffer into a 4x4 color target, exact storage-buffer readback,
  fragment output pixel checks, compute submodule v3 wrappers including their
  error paths, resource statistics, and teardown.
- Phase 7 per-encoder render statistics: `RenderStats` (render passes, draw
  calls, indexed draw calls, dispatches, barriers, push-constant calls,
  pipeline bindings, descriptor bindings, vertex-buffer bindings, index-buffer
  bindings), `empty_render_stats()`, and `CommandEncoder.stats()`. Counters
  reset with the encoder and advance only for successfully recorded commands;
  `bind_pipeline` counts one descriptor binding per set re-bound with the
  pipeline and `bind_group` counts only when a pipeline is already bound.
- Phase 7 CPU pixel conversion: `texture_convert_pixels(src_format, dst_format,
  src, dst, width, height)` on the root module and `convert_pixels` in
  `nirqoba_graphics.texture`. Supports same-format byte copies (including
  `Rgba32Float`), RGBA8/BGRA8 channel swaps for UNORM and sRGB without sRGB
  decoding, and UNORM RGBA8/BGRA8 to `Rgba32Float` expansion (`byte / 255`).
  sRGB to `Rgba32Float`, `Rgba32Float` sources, depth formats, unknown formats,
  null pointers, and non-positive dimensions are rejected with `Unsupported` or
  `InvalidArgument`.
- Phase 7 GPU mipmap generation: `Image.generate_mipmaps()` fills levels 1 to
  N-1 with linear blits from the previous level and leaves the image
  shader-readable. Implemented for 8-bit RGBA8/BGRA8 UNORM/sRGB images with
  more than one mip level; single-level images report `InvalidArgument`, other
  formats `Unsupported`, and destroyed images `InvalidState`. `Image.readback`
  remains base-mip only.
- Phase 7 GPU timing: `DeviceCapabilities.supports_timestamps` and
  `timestamp_period_ns`; `Device.create_gpu_timer()`, `GpuTimer` (`is_valid`,
  `last_error`, `read`, `destroy`), `GpuTiming`, `empty_gpu_timing()`, and
  `CommandEncoder.start_timer(timer)`/`end_timer(timer)`. A timer pair is
  recorded outside render passes on one recording encoder with a query-pool
  reset and top-of-pipe/bottom-of-pipe timestamp writes. `read()` is
  non-blocking: it reports `available == false` until a completed submission has
  produced both timestamps, then returns raw ticks and elapsed milliseconds
  derived from the timestamp period.
- Phase 7 post-processing: `Device.create_post_process(fragment_shader,
  pipeline_layout, color_format)` creates a `PostProcess` handle that owns an
  embedded full-screen clip-space vertex shader (triangle with UV output) and a
  graphics pipeline for a one-set layout and an RGBA8/BGRA8 UNORM/sRGB color
  format. `PostProcess.apply(encoder, target, bind_group)` records a complete
  color-only target pass that binds set 0, draws the full-screen triangle, and
  ends the pass. Targets with depth, other color formats, destroyed handles,
  missing or mismatched bind groups, an active pass, and non-recording encoders
  are rejected with structured errors. The fragment shader controls output; no
  blending or multi-pass chain is implied.
- `tests/shaders/explicit_lod.frag.spv` added to `tools/make_spirv.py`: a
  combined-image-sampler fragment shader that samples at a push-constant LOD
  with `OpImageSampleExplicitLod`, used to verify non-base mip levels.
- `nirqoba_graphics.texture` is now module version 4 (adds `GpuTiming` and
  `convert_pixels`) and `nirqoba_graphics.render` is now module version 6 (adds
  `RenderStats`, `GpuTiming`, `GpuTimer`, `PostProcess`, `empty_render_stats`,
  and `empty_gpu_timing`).
- Phase 7 texture utilities validation: `tests/texture_utilities.nrqba` runs
  229 checks covering capability timing fields, default snapshots, CPU pixel
  conversions and error paths, GPU mipmap generation with explicit-LOD probes
  of levels 1 and 2 (base-level readback unchanged), post-process creation and
  apply error paths plus a full-screen composite, exact render-stat tuples for
  graphics and compute encoders, GPU timer lifecycle and reads, destroyed-handle
  behavior, and teardown resource statistics.
- Phase 7 reproducible benchmark workload: `tests/benchmark_workloads.nrqba`
  runs as part of the regular suite, printing one stable scenario label and
  one integer-averaged microseconds-per-operation value per scenario for
  uncached and caller-cached graphics pipeline creation, uncached compute
  pipeline creation, solid/textured full-screen frames with
  `submit_and_wait`, record-only encoders (single pass, 8 alternating passes,
  and through `end()`), a two-pass frame, an empty `submit_and_wait`, compute
  dispatches with a barrier, staged 4 KB image upload, direct 4 KB storage
  buffer upload, and 8x8 render target create/destroy. The workload also
  checks the final rendered frame pixels and compute results. Baseline numbers
  measured on the validated Intel Iris Xe adapter and the interpretation of
  the synchronous-frame timings (GPU/driver wake-up latency dominates) are
  recorded in `docs/validation.md`.

- Phase 8 deterministic test backend: `BackendKind.Test` (a driver-free,
  CPU-only backend) plus `backend_info(kind)` and `resolve_backend(requested)`
  for backend metadata and resolution. A `Test` instance exposes one synthetic
  adapter ("Nirqoba Test Backend") and a device reporting zeroed identity,
  heap, API, driver, and timestamp fields with a fixed capability snapshot
  (256-byte push constants, 16384 2D image limit, 8 color attachments, compute,
  sampled images, depth, and no swapchain, timeline, or timestamp support).
  Buffers, images, views, samplers, render targets, shader modules, bind group
  layouts, bind groups, pipeline caches, pipelines, and command encoders are
  validated and tracked on the CPU: buffer storage is host memory with direct
  map/write/read/upload/download, images copy bytes in host memory, render
  targets allocate their embedded attachments, bindings and pipeline state are
  checked in the same order as the Vulkan path, and command recording checks
  pass/pipeline/buffer/viewport/scissor/push-constant/dispatch rules and
  accumulates render statistics. Submissions complete immediately, image
  layouts are applied at completion, and surfaces, swapchains, pipeline-cache
  serialization, anisotropic samplers, and GPU timers report `Unsupported`.
  The test backend never executes GPU work and never loads a Vulkan driver;
  it is Windows-independent.
- Phase 8 deterministic backend validation: `tests/test_backend.nrqba` runs
  434 checks covering backend metadata and resolution, synthetic adapter and
  device capabilities, queues, buffers, images, views, samplers, render
  targets, shaders, bind group layouts and groups, pipeline caches, graphics
  and compute pipelines, command encoder validation and statistics, full
  cross-device isolation, driverless surface/swapchain/timer paths, the null
  backend, repeated instance cycles, and exact resource accounting through
  teardown.
- Phase 8 resource-lifetime and failure-injection stress coverage:
  `tests/stress_resources.nrqba` (210 checks) runs repeated real-GPU rounds
  that allocate, map, transfer, draw with, compute with, and destroy every
  resource family (buffers, images, views, samplers, render targets, bind
  groups, graphics and compute pipelines, command encoders) interleaved with
  scope-drop cleanup, asynchronous uploads, deferred reaping, and block-scoped
  transient resources. After every round the live/allocated/deferred counters
  return to zero while cumulative allocation counters keep growing. A
  failure-injection phase verifies structured errors for invalid arguments,
  invalid state, unsupported features (including anisotropic-sampler rollback
  after the color attachment allocation), and cross-device use without
  disturbing live accounting; every draw, dispatch, upload, and readback is
  verified by byte-exact or pixel-exact readback on hardware.
- Phase 8 swapchain recreation stress coverage:
  `tests/stress_swapchain.nrqba` (54 checks) runs 18 resize/recreate rounds
  across four window extents with cleared presents, back-to-back frames, and
  abandoned frames/ended encoders across same-size recreation, plus three
  minimize/restore cycles and ordered shutdown on real Vulkan hardware.
- Phase 8 graphics integration fixtures and real-GPU smoke tests:
  `tests/fixtures_graphics.nrqba` (74 checks) loads every committed shader
  fixture (stage, expected word counts, unsupported-stage rejection), builds
  a pipeline matrix spanning TriangleList/TriangleStrip/LineList, back/front
  culling, clockwise/counter-clockwise winding, sRGB and depth state, a
  stride-32 mesh vertex layout, a 16-byte push-constant graphics layout, a
  128-byte mesh push-constant layout, and cached graphics/compute pipelines,
  then runs a real-GPU depth-tested textured quad verified by color and depth
  readback and a compute fill/double chain verified by exact storage-buffer
  download.
- Stress tests route repeated state reads through small helper functions as a
  workaround for a compiler stale-read issue in very large functions; this is
  recorded in `docs/validation.md`.
- `0.1.0` documentation set: `docs/getting-started.md` (SDK integration and
  dependency setup, quickstart, and examples), `docs/api-reference.md` (every
  public type, enum, helper, and class method with module versions and fixed
  limits), `docs/guides.md` (shader loading and descriptor rules, pipelines and
  push-constant sizing, buffers/images/textures/render targets, offscreen and
  windowed recording, compute, render graph, meshes/materials/post-processing,
  statistics and timers, lifetimes, and Nirqoba language notes), and
  `docs/limitations.md` (consolidated feature gaps, unverified areas,
  unresolved compiler requirements, and release status).
- 2D sprite example, `examples/2d_sprites`: a Win32 960x540 window with a
  swapchain, a procedural 8x8 checker texture bound through a combined image
  sampler, an 80-byte push-constant layout for `sprite.vert.spv` /
  `sprite.frag.spv`, the shared quad mesh, four tinted bouncing sprites,
  resize/minimize recreation, and a `--frames=N` exit option. Built and run on
  the validated Vulkan hardware (`--frames=3` presented 3 frames, exit 0), and
  the existing `examples/rotating_cube` was reverified the same way.

### Changed

- Phase 7 resource and pipeline reuse, guided by measurements on the validated
  Intel adapter:
  - A device-owned default `VkPipelineCache` (created during device
    initialization; creation failure is non-fatal and falls back to per-call
    transient caches) is now used for uncached graphics pipeline creation,
    including material and post-process pipelines. Repeated uncached
    create/destroy of one full-screen solid pipeline dropped from 4–5 µs to
    about 3 µs per call, matching caller-cached creation. Compute pipeline
    creation deliberately keeps a short-lived per-call cache: on the validated
    Intel driver any reused non-empty cache made compute pipeline creation
    slower (about 2 µs with a fresh cache versus 50–120 µs per call), which is
    documented in the code. `Pipeline.is_cached()` still reports only
    caller-supplied caches.
  - Completed fences are reset and pooled on the device (up to 8) instead of
    being destroyed and recreated for every submission. Pooled fences are used
    after successful waits in encoder `wait`/`destroy`, pending transfers, and
    deferred reaping; failed submissions, reset failures, and a full pool
    still destroy the fence. Empty encoder `submit_and_wait` dropped from
    about 5 µs to 1–4 µs per call.
  - Up to 8 immutable `VkRenderPass` objects are cached per device, keyed by
    color format, depth presence, color/depth clear flags, and initial
    layouts; framebuffers remain per-pass because they name the attachments.
    A miss beyond the eight entries creates an encoder-owned render pass that
    the encoder destroys with its framebuffers. Recording an encoder with
    eight alternating render passes dropped from about 15–16 µs to 13–14 µs.
    Pooled fences, cached render passes, and the default pipeline cache are
    internal only and are released during device teardown after pending and
    deferred work is drained.
- Phase 7 reuse validation: `tests/pipeline_reuse.nrqba` covers repeated
  uncached and caller-cached graphics and compute pipeline creation (with
  `is_cached()` reporting only caller-supplied caches), a destroyed cache
  rejecting both pipeline families with `InvalidState`, eight render-pass
  cache configurations exercised with changing clear colors and depth values
  across RGBA8/BGRA8 UNORM/sRGB targets, cache overflow falling back to
  encoder-owned render passes (verified by LOAD-preserved color, depth clear
  readback, and error state, across two rounds), twelve in-flight submissions
  exceeding the fence pool followed by a second round that reuses pooled
  fences, destruction of a submitted encoder, and restoration of live,
  allocated, and deferred resource counters with monotonic cumulative
  counters.

### Fixed

- `Frame.is_valid()` now reports `false` once the swapchain that produced the
  frame has been recreated (or minimized), matching the rejection of
  `present()`/encoder submission with `InvalidState`.
- Swapchain recreation now destroys and recreates its synchronization objects
  after the device has been idled, preventing a stale signaled semaphore from
  an abandoned frame from breaking the next acquisition.
