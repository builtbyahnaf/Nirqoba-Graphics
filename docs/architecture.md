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
                 +--> internal/platform  private platform boundary (window-system surface)
                 v
     lib/vulkan, lib/win32, lib/std/*   existing SDK foundations
```

### Public layer

- `graphics.nrqba` owns the shared public types that do not depend on a
  backend: error categories, backend kinds, adapter/device descriptions,
  capability flags, and the backend-independent handle classes (`Instance`,
  `Adapter`, `Device`, `Queue`, `Surface`). Each handle stores its native state
  behind a private owned pointer to an internal state struct; no Vulkan type
  appears in a public signature.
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

`internal/vk_ext.nrqba` is a private ABI extension over the committed
`lib/vulkan` package. It defines only the physical-device properties and
memory-properties layouts, extension enumeration, feature-query structures, and
the additional `vkGetInstanceProcAddr` entry points that the shared loader does
not expose. Instance, device, queue, and surface dispatch still come from
`vulkan.VulkanInstance` and `vulkan.VulkanDevice`.

`internal/platform.nrqba` is the platform boundary. It is the only library file
that imports a native window-system binding (`win32_vulkan` on Windows) and the
only place that converts an opaque `ptr void` native handle into a surface. The
rest of the internal layer asks it for the required instance extension name,
whether native surfaces exist on this platform, and surface creation itself;
instance creation enables the surface extension when the instance reports it.
Public modules never name a native window-system type. Adding a platform is a
compile-time selection in this one module; `docs/platform-support.md` records
the audit of platform-specific code, the Linux X11/XCB/Wayland requirements,
and the steps for adding a platform.

## Ownership and lifetimes

- Public `Instance`, `Adapter`, `Device`, `Queue`, `Surface`, resource, and
  pipeline values are handles with explicit ownership. Passing one to another
  object does not transfer ownership unless an API says so.
- `Adapter`, `Device`, `Queue`, and `Surface` copy a snapshot of the `Instance`
  owner (native instance handle, dispatch tables, extension availability).
  They are non-owning children of that instance: destroy dependents before
  their parent. Automatic scope cleanup runs in reverse declaration order, so
  declaring `instance`, then `adapter`, then `device` naturally tears down
  `device`, `adapter`, `instance`.
- `destroy()` releases the object once. Double destroy is a safe no-op. A
  device must be idle before its dependents are released; `Device.destroy()`
  calls `wait_idle` before destroying the device, and high-level shutdown
  helpers enforce the full order.
- `Queue` is a non-owning view of a queue owned by its `Device`; its
  `destroy()` only invalidates the handle.
- GPU execution lifetime is separate from lexical CPU scope. Submitted command
  buffers may still reference buffers/images after a function returns, so
  resource release is deferred until verified completion (fences first, timeline
  semaphores where supported).
- Every creation path records what it acquired and rolls it back on failure in
  reverse order: views -> images -> memory -> buffers -> device -> surface ->
  instance.

## GPU resources and memory (Phase 3)

- `Buffer`, `Image`, `ImageView`, and `Sampler` are backend-independent handles
  declared in the root package. Each owns a heap-allocated internal state
  struct through `owned ptr`, ties its lifetime to a copy of the device state
  pointer, implements `Drop` (which calls idempotent `destroy()`), and then
  releases the state allocation through CDMM.
- Buffer and image memory comes from an internal suballocating pool allocator
  (`internal/allocator.nrqba`). Pools are grouped by `(memory_type_index,
  allocation class)` where the class separates buffers from images. Each pool
  owns large `VkDeviceMemory` blocks (8 MiB default, 64 MiB maximum, persistent
  host mapping for host-visible memory types); resources are placed inside a
  block with best-fit search over coalesced free ranges, honoring the driver's
  `VkMemoryRequirements` size and alignment. Allocations at or above the
  dedicated threshold (16 MiB) get their own block. Dedicated blocks hold one
  allocation at offset 0 and are freed as soon as that allocation is freed;
  pooled blocks stay resident and are reused or trimmed. Block creation is
  budget-aware: the preferred block size is checked against the effective
  budget and the memory heap size, empty pooled blocks are released under
  pressure, and a pooled request that does not fit the preferred block size
  falls back to the smallest page-aligned block that satisfies it. Alignment
  and memory-type requirements are read from the driver rather than assumed.
  Memory-type selection scores usable types by the requested properties:
  device-local requests require `DEVICE_LOCAL`, host-visible requests require
  `HOST_VISIBLE` and `HOST_COHERENT`. On integrated/UMA adapters a
  device-local request may legally resolve to host-visible memory; resources
  report the properties of the memory type they actually received
  (`is_host_visible`, `is_device_local`, `memory_type_index`,
  `memory_alignment`).
- Buffers are created with usage derived from `BufferKind`; staging buffers are
  always host visible. `map`/`unmap` and `write`/`read` operate only on mapped
  coherent host-visible memory. Synchronous `upload`/`download` use a direct
  host copy when the selected memory is host visible; otherwise, and always
  for `upload_async` on a device-local request, data is copied into an internal
  host-visible staging allocation and transferred by a one-time command buffer
  on the device's transfer command pool. Staging allocations are internal and
  are not reported in `ResourceStats`.
- Images are device-local, optimal-tiling 2D textures with base-mip `upload`
  and `readback` (layout `UNDEFINED` before first upload, then
  `SHADER_READ_ONLY_OPTIMAL`; readback stages into a host-visible buffer and
  restores the shader-read layout). Image views and samplers are created from
  validated descriptors; sampler anisotropy is rejected with `Unsupported`
  rather than silently ignored.
- Deferred destruction: one-time transfer work is tracked in a fixed pending
  table (command buffer, fence, staging allocation). A resource destroyed while
  its upload is pending is invalidated immediately (`is_valid()` false, later
  operations report `InvalidState`) and its native objects are parked in a
  deferred table together with their byte count. `process_deferred()` polls
  completion fences without blocking and releases parked objects once related
  pending work has completed; `flush_deferred()` waits on pending fences first;
  if the deferred table is full the device flushes before parking; device
  `destroy()` waits for pending work and releases everything before destroying
  the device.
- `ResourceStats`: `live_buffers`, `live_images`, `live_image_views`, and
  `live_samplers` count live handles; `allocation_count` counts buffer and
  image allocations (not samplers or views); `allocated_bytes` is live buffer
  and image allocation size; `deferred_bytes` is retired bytes whose native
  objects await verified completion; `total_allocated_bytes` is cumulative
  requested resource bytes since device creation. Staging allocations are
  excluded.
- Resource errors are sticky per handle (`last_error()`), reset to `None` by a
  successful mutation, and reported through the same `ErrorKind` enum.
  Destroyed or failed-construction handles reject every operation with
  `InvalidState` (a failed descriptor reports its descriptor-specific kind,
  such as `InvalidArgument` or `Unsupported`).

## Shaders, pipelines, and command recording (Phase 4)

- `Shader`, `BindGroupLayout`, `PipelineLayout`, `BindGroup`, `PipelineCache`,
  `Pipeline`, and `CommandEncoder` follow the same handle pattern as Phase 3
  resources: each is declared in the root package, owns a heap-allocated
  internal state struct through `owned ptr`, snapshots the device state
  pointer plus the native device and dispatch tables, implements `Drop`
  (idempotent `destroy()`), and surfaces failures through a sticky
  `last_error()`.
- Shader modules are SPIR-V words validated before upload: header magic,
  version, word count, and the entry-point execution model vs. the requested
  `ShaderStage` are checked on the CPU, so malformed input never reaches the
  driver. Loading from file and from memory share the same validator.
- `BindGroupLayout` owns a `VkDescriptorSetLayout` built from validated
  descriptor bindings. `PipelineLayout` owns a `VkPipelineLayout` and a
  private descriptor pool sized for its sets, and records a monotonically
  increasing *serial* that identifies the layout instance. `BindGroup` is
  allocated from that pool for one set index and records both its layout
  serial and a binding-type mask. Updates (`update_buffer`, `update_image`,
  `update_sampler`, `update_image_sampler`) validate the set index, binding,
  descriptor kind, live resource, and buffer range before writing the
  descriptor; `is_complete()` reports whether every declared binding has been
  written.
- `Pipeline` snapshots its layout's serials and vertex-binding mask at
  creation. A `BindGroup` created from a different layout instance (or a
  later-recreated layout) carries a different serial and is rejected at bind
  time. `Pipeline` also records the color format, depth usage, and depth
  attachment format it was compiled for, which the encoder checks against the
  active render pass.
- Uncached pipeline creation passes a transient `VkPipelineCache` through the
  same build path as `PipelineCache`-backed creation and destroys it
  afterwards, so there is one validation/creation code path regardless of
  caching. `PipelineCache` wraps `VkPipelineCache`, can be loaded from a file
  (unreadable, empty, or non-word-aligned files yield an invalid cache with
  `InvalidArgument`; loader-rejected data is mapped through the same creation
  error rules), saved to a file, and reports its serialized size.
  `is_cached()` reports whether a cache was supplied, not a hit.
- `CommandEncoder` owns one command buffer, one fence, and a tracking block:
  recording state, submitted/completed flags, up to 8 passes with the color
  target and optional depth attachment each pass wrote, up to 3 bound bind
  groups, up to 16 vertex buffers, the bound index buffer and type, and the
  active pipeline snapshot. All recording methods validate against that
  tracking block before recording native commands. A recording error is
  sticky and blocks submission; `begin_render_pass` and
  `begin_render_pass_with_depth` cross-check the pass description against the
  attachment views (including depth-view aspect coverage) and the pipeline's
  format/depth state; `bind_pipeline` requires the depth format to equal the
  pass's active depth attachment format.
- Image layout tracking: the encoder reads each attachment's current layout
  from its internal image state when a pass begins. When a pass is submitted
  through `wait` (or `destroy` after a verified submit), the encoder updates
  the tracked layout of each written attachment to its post-pass layout
  (`COLOR_ATTACHMENT_OPTIMAL` for color, `DEPTH_STENCIL_ATTACHMENT_OPTIMAL`
  for depth) so a later upload/readback or pass observes the real layout.
  Layouts are only applied after the fence confirms completion.
- Submission uses the device's graphics queue; `wait` blocks on the fence,
  `submit_and_wait` does both, and `destroy` before `wait` submits then blocks
  on the fence before releasing the command buffer, so scope cleanup never
  frees work in flight.
- Destroy-after-device-teardown guard: `Device.destroy()` waits idle first,
  but a dependent handle may still be destroyed afterwards. Every native
  destroy/unmap path (shader, bind group layout, pipeline layout, bind group,
  pipeline cache, pipeline, buffer unmap) checks that the owning device state
  is still valid and matches the native device before calling a Vulkan
  function; otherwise it only invalidates the handle. This keeps arbitrary
  cleanup order memory-safe.
- Attachment, pipeline, bind group, and buffer dependencies are non-owning:
  the encoder validates liveness and device identity at each call and at
  submit time rather than retaining references. Destroying a resource the
  encoder still references invalidates later encoder checks.

## Presentation, frames, and textured rendering (Phase 5)

- `Swapchain`, `Frame`, and `Texture` are root-package handles following the
  same convention: one `owned ptr` to an internal state block, a device state
  snapshot for liveness checks, idempotent `destroy()`, and `Drop` cleanup.
  Only one heap allocation is made per handle: `GfxSwapchainState` embeds its
  per-image `GfxImageState`/`GfxImageViewState` blocks, and `GfxTextureState`
  embeds its image, view, and sampler blocks. Helper routines receive named
  state locals by `borrow ptr`, so the compiler still sees the allocation as
  moved into the returned handle.
- `Device.create_swapchain(surface, desc)` validates width/height (`>= 0`),
  present mode (FIFO only), frame count (`1..=3`), and live device/surface
  before touching the backend. Invalid descriptions yield an invalid handle
  whose `last_error()` says why; every later operation on that handle reports
  `InvalidState`. The native swapchain is FIFO, creates its own image views,
  and uses the requested size on non-Win32 surfaces or the surface's current
  extent when defined.
  `Device.create_texture(desc, pixels, byte_count, sampler)` creates the image,
  uploads the pixel data, creates the view and sampler, and rolls back partial
  creation on failure.
- `Swapchain.acquire_frame()` waits on the slot's in-flight fence if needed,
  resets it, acquires the next image with the slot's `image_available`
  semaphore, and returns a `Frame` recording slot, image index, extent,
  and the swapchain generation. Submitted frames signal the per-image
  `render_finished` semaphore and present waits on it with the slot's fence
  tracking when the slot may be reused.
- `Swapchain.recreate(width, height)` waits for device idle, rebuilds the
  native swapchain and image views, destroys and recreates all per-slot and
  per-image semaphores and fences (so an acquired-but-abandoned frame cannot
  leave a signaled semaphore that would be waited on again), and bumps the
  generation. On a zero-sized extent it records `minimized`, clears the
  extent and image metadata, and returns `Ok`; `acquire_frame()` then reports
  `SwapchainOutOfDate` and `recreate()` keeps the swapchain minimized until a
  positive extent arrives. `is_valid()` is true only when usable, not
  minimized, and not out of date.
- A `Frame` is valid only while alive, acquired, not presented, and the owning
  swapchain is alive and at the same generation. `Frame.present()` requires
  that an encoder bound to the frame has already submitted (otherwise the
  frame is left alive and `InvalidState` is returned); an acquired frame
  destroyed or dropped without submission/presentation is presented
  implicitly using an empty submission to consume the acquire semaphore, so
  the swapchain remains consistent. A frame from an older generation reports
  invalid, `present()` returns `InvalidState`, and an encoder bound to it
  rejects `submit()` with `InvalidState`.
- Frame passes: `CommandEncoder.begin_render_pass_frame(frame, desc)` and
  `begin_render_pass_frame_with_depth(frame, depth_view, desc)` begin a render
  pass whose color attachment is the acquired swapchain image view. The
  desired `RenderPassDesc.use_depth` must match the entry point, depth
  views must match the depth pipeline's format, the frame extent, and the
  full-aspect rule (`Depth` for `Depth32Float`, `DepthStencil` for combined
  formats), and a second encoder cannot begin a pass on a frame bound to
  another encoder.
  Encoder record failures set `error_kind` without invalidating the encoder.
- Bind order: descriptor sets may be bound before the pipeline (each
  `BindGroup` is validated against its layout serial) and the encoder records
  `vkCmdBindDescriptorSets` when the pipeline is bound; binding a group after
  the pipeline is also accepted. Pipelines compiled with depth state are
  rejected in color-only passes. Push constants are staged from a caller byte
  buffer into the pipeline layout's declared range.
- `Texture` pairs an uploaded `Image`, its `ImageView`, and a `Sampler`.
  `upload` validates byte count and refreshes the image (retaining the
  shader-read layout); `bind(group, binding)` is a convenience over
  `BindGroup.update_image_sampler` that validates the binding kind and liveness.
- Shader assets for tests and the example are produced by the committed
  `tools/make_spirv.py`, a small Python SPIR-V assembler (no `glslc`/`spirv-val`
  on the validation machine). It emits the vertex/fragment mesh pair used by
  the textured cube workflow: position/UV/normal attributes, an MVP + model
  matrix push-constant block, a combined image sampler at set 0 binding 0, a
  GLSL.std.450 `FMax` extended instruction, and Y-flipped Vulkan clip space.
  Winding matches a world-CCW-from-outside area with
  `math3d.perspective_vk` Y-flip under `FrontFace.CounterClockwise` and
  `CullMode.Back`.
- The public 3D workflow is demonstrated by `examples/rotating_cube`: a
  hidden-window render loop drawing an indexed, checker-textured,
  depth-tested cube through `CommandEncoder.begin_render_pass_frame_with_depth`,
  resizing through `Swapchain.recreate`, and exiting after `--frames=N`
  presented frames.
- Known driver behavior on the validation machine: `vkCreateGraphicsPipelines`
  can return `VK_SUCCESS` with a null pipeline when SPIR-V is invalid; the
  library treats a null pipeline as `PipelineCreationFailed` (with diagnostic
  code 0).

## Cameras, render targets, render graph, meshes, and materials (Phase 6)

- Camera, quaternion, and transform math live in the root module and build on
  the shared `lib/std/math3d` (`Vec3`, `Vec4`, column-major `Mat4`, and the
  Vulkan projection helpers). `Quat` uses axis-angle construction, composition,
  conjugation, normalization, vector rotation, and conversion to a rotation
  matrix (`quat_to_mat4`). `Transform` is a TRS value; `transform_mul`
  composes parent and child transforms, `transform_point` applies translation,
  rotation, and scale, and `transform_direction` applies rotation and scale
  only. `mat4_ortho_vk` maps depth into Vulkan's `[0, 1]` range with Y down.
  `Camera` stores eye, target, up, vertical field of view, aspect, and near/far
  planes, or orthographic height; `camera_view`, `camera_projection`, and
  `camera_view_projection` produce matrices, and `camera_is_valid` rejects
  degenerate configurations (coincident eye/target, collinear up, zero
  extent/aspect, non-positive near plane, far not past near).
- `RenderTarget` embeds its state and owns a color image and view, a sampler,
  and (optionally) a depth image and view. `render_target_desc(width, height,
  color_format, with_depth)` and `default_render_target_desc()` build
  descriptors; `create_render_target` / `create_render_target_with_sampler`
  validate extent, format, and sampler before allocating, and roll back on
  failure. `upload_color` and `read_color`/`read_depth` transfer through
  staging buffers and validate byte counts. `read_color` leaves the color image
  in shader-read layout so the target can be sampled or rendered into again;
  `bind_color_texture(group, binding)` refreshes the target's view into an
  existing combined-image-sampler binding. `begin_render_target_pass` requires
  `RenderPassDesc.use_depth == target.has_depth()` and reports
  `InvalidArgument` on a mismatch. Targets are accounted in `ResourceStats`
  only through their images.
- `RenderGraph` is a CPU-only planner with fixed limits (32 resources, 32
  passes, 8 reads and 8 explicit forward dependencies per pass, 320 planned
  transitions, 1024 dependency edges). Resources are declared as Color, Depth,
  or Texture; passes name one color attachment, optional depth attachment,
  sampled reads, and explicit dependencies. `compile()` derives
  write-after-write, write-after-read, and read-after-write edges against the
  latest earlier writer or reader, treats Texture resources as external inputs
  that start in ShaderRead, collapses duplicate reads/dependencies, rejects
  read-before-write hazards and cycles with `InvalidState`, and orders ready
  passes deterministically by lowest pass index. `execution_order`,
  `pass_dependency_count`/`pass_dependency`, and
  `transition_count`/`transition` expose the result; every read is planned
  before the pass's color attachment and depth attachment, and a transition is
  only emitted when the tracked layout actually changes. The planner records
  no GPU commands and has no automatic barriers or transient resource aliasing:
  the application still records passes and barriers through `CommandEncoder`.
- `VertexLayoutDesc` helpers (`default_vertex_layout_desc`,
  `vertex_format_size`, `vertex_layout_add_attribute`,
  `vertex_layout_is_valid`, and the `vertex_layout_position` /
  `_position_color` / `_position_uv` / `_position_uv_normal` presets) describe
  interleaved binding-0 vertex streams;
  `pipeline_desc_apply_vertex_layout` copies a layout into a `PipelineDesc`.
- `Mesh` owns host-visible vertex and (optionally) index buffers.
  `Mesh.create` and `Mesh.create_indexed` validate counts, stride, topology,
  index type, and index range before allocating, compute 64-bit byte sizes,
  and roll back on failure. `bind`, `draw`, and `draw_instanced` record into an
  encoder; `create_quad_mesh` builds the shared indexed position+UV quad
  (20-byte stride, 6 `Uint16` indices) used by the scene helpers.
- `Material` bundles a 32-byte uniform buffer, an RGBA8 albedo texture with a
  sampler, a bind group layout (binding 0 combined image sampler for the
  fragment stage, binding 1 uniform buffer for the fragment stage), a
  128-byte push-constant pipeline layout, and a bind group at set 0. Each
  material owns a fresh layout serial, so a pipeline created from it only
  accepts that material's bind group. `Material.create` uploads a white
  default albedo; `create_textured` validates that `byte_count == width *
  height * 4`; `set_params` rewrites the uniform values and `set_albedo`
  replaces the image contents. `bind` validates the encoder and material and
  binds the material's set 0 group; callers using a custom pipeline record
  their own push constants after binding.
- Packing helpers bridge the public layer and the built-in shaders:
  `material_params_write` (eight floats: base color RGBA, roughness, metallic,
  emissive, padding), `mat4_write`, `vec4_write`, `scene_mvp`,
  `scene_write_push_constants` (MVP followed by the model matrix, 128 bytes),
  `scene_write_camera_model`, `quad_2d_matrix` (2D clip-space scale and
  translation), and `sprite_write_push_constants` (transform, tint, 80 bytes).
- Built-in material shader math: the material uniform contributes base color,
  roughness, metallic, and emissive; lighting is a fixed light at +Z with an
  ambient term of 0.25 plus 0.75 Lambert on the interpolated normal, plus
  additive emissive, so `rgb = albedo.rgb * base_color.rgb * (0.25 + 0.75 *
  max(dot(n, (0, 0, 1)), 0)) + albedo.rgb * base_color.rgb * emissive` and
  `alpha = albedo.a * base_color.a`. Roughness and metallic are stored for
  custom shaders only. The built-in pipeline has no blending; the sprite
  shaders output albedo multiplied by tint with the same no-blend rule.
  `draw_scene_mesh` binds the material's set 0, binds the pipeline, binds the
  mesh at vertex binding 0, pushes the 128-byte scene block (MVP then model)
  built from the camera and model matrices, and draws one instance. The
  built-in material fragment shader reads base color, roughness, metallic,
  and emissive from the material's uniform buffer and the albedo from its
  texture.
- `tests/scene_render.nrqba` connects the pieces on real hardware: a compiled
  five-resource, three-pass plan (`scene` writing color+depth, `overlay`
  writing a second color target with an explicit dependency, `composite`
  reading the first color target) is executed in the planner's order on three
  render targets, sharing one indexed mesh between the material pipeline and
  a sprite pipeline, then re-rendered with updated material parameters and
  composited again. Pixel and depth readbacks, resource statistics, and
  planner accessors are all asserted.

## Compute pipelines, dispatch, and synchronization (Phase 7)

- Compute pipelines reuse `GfxPipelineState` and the public `Pipeline` handle
  with an `is_compute` flag. `Device.create_compute_pipeline(shader, layout)`
  and `Device.create_compute_pipeline_cached(shader, layout, cache)` validate
  the device, layout, compute-stage shader, device identity, compute
  capability, and core entry points before calling `vkCreateComputePipelines`.
  Uncached creation uses a transient pipeline cache exactly like graphics
  pipeline creation; cached creation uses the caller's cache.
  `Pipeline.is_compute()` distinguishes the two pipeline families. Compute
  pipelines report no depth, `Rgba8Unorm` color format, and `TriangleList`
  topology as inert defaults.
- `pipeline_layout_finish` declares push-constant ranges for the vertex,
  fragment, and compute stages together, so one pipeline layout works for
  either pipeline family. Bind group layouts accept storage-buffer bindings at
  the compute stage, and `BindGroup.update_buffer` requires a
  `BufferKind.Storage` buffer for a storage-buffer binding.
- `storage_buffer_desc(size)` returns a host-visible `BufferKind.Storage`
  description and `create_storage_buffer(device, size)` allocates it through
  the device. `nirqoba_graphics.compute` (module version 3) re-exports the
  related types and adds wrappers for storage buffers, bind-group layout
  entries, plain/cached compute pipelines, dispatch, compute and
  compute-to-graphics barriers, and `readback_storage_buffer`, which delegates
  to `Buffer.download` after the caller has waited on submission.
- Compute recording is separate from render passes. `CommandEncoder.bind_pipeline`
  accepts a compute pipeline only outside a render pass; it validates any
  already-bound descriptor sets against the compute pipeline's set-layout
  serials, records the pipeline with `VK_PIPELINE_BIND_POINT_COMPUTE`, and
  re-binds bound sets. `bind_group` outside a pass requires a bound compute
  pipeline and records against the compute bind point, and `push_constants`
  outside a pass requires a compute pipeline and uses
  `VK_SHADER_STAGE_COMPUTE_BIT`. Graphics bind group before pipeline ordering
  inside render passes is unchanged.
- `CommandEncoder.dispatch(x, y, z)` requires a recording encoder, no active
  render pass, a live compute pipeline, nonzero counts on all three axes, and
  every descriptor set in the pipeline layout bound, live, complete,
  device-matching, and serial-matching. It records `vkCmdDispatch` through
  `GfxVkDeviceExt.pfn_cmd_dispatch`.
- `CommandEncoder.compute_barrier()` records a global memory barrier from
  compute shader writes to compute shader reads and writes.
  `CommandEncoder.compute_to_graphics_barrier()` records a barrier from compute
  shader writes to vertex and fragment shader reads. Both require a recording
  encoder outside a render pass. They are coarse pipeline barriers, not
  per-buffer barriers.
- `tests/shaders/compute_fill.spv`, `compute_double.spv`, and
  `storage.frag.spv` are assembled by `tools/make_spirv.py`.
  `compute_fill.spv` declares set 0 binding 0 as a storage-buffer runtime array
  of `float` and, with local size (4, 1, 1), writes
  `float(gl_GlobalInvocationID.x) + push_constant.addend` at the same index.
  `compute_double.spv` doubles each element of the same runtime array in place.
  `storage.frag.spv` reads element 0 of a read-only storage buffer at set 0
  binding 0 and outputs `vec4(value, 0, 0, 1)`.

## Texture utilities, post-processing, statistics, and timing (Phase 7)

- Image formats cover `Rgba8Unorm`, `Rgba8Srgb`, `Bgra8Unorm`, `Bgra8Srgb`,
  `Rgba32Float`, `Depth32Float`, `R8Unorm`, `Rg8Unorm`, `Rgba16Float`,
  `R32Float`, `R32Uint`, `Depth24UnormStencil8`, and `Depth32FloatStencil8`.
  `image_init` validates the format, dimensions, mip count, depth support, and
  requested usage bits before allocating.
  `usage = 0` resolves to the default combination (transfer source/destination,
  sampled, and the attachment matching the format class). Unknown usage bits
  and class mismatches are `InvalidArgument`; the required format-feature bits
  (queried with `vkGetPhysicalDeviceFormatProperties` on Vulkan, or a
  deterministic table on the test backend) are checked next and a missing
  feature is `Unsupported`. The resolved usage is stored on the image state
  and forwarded to `vkCreateImage`; `GfxFormatSupportOut` exposes the feature
  booleans plus extents and mip limits from
  `vkGetPhysicalDeviceImageFormatProperties` for the default usage.
- Depth/stencil: `Depth24UnormStencil8` and `Depth32FloatStencil8` map to
  `VK_FORMAT_D24_UNORM_S8_UINT` and `VK_FORMAT_D32_SFLOAT_S8_UINT`, report
  `is_depth` and `has_stencil`, and classify as depth-class for usage
  validation. Image views store an aspect kind (`Color`, `Depth`, `Stencil`,
  `DepthStencil`); `image_view_init_with_aspect` validates the selection
  against the format class. Transfer copies (upload/readback) use the depth
  aspect only (`image_format_copy_aspect`) while pipeline barriers cover the
  format's full aspect. Render passes and pipelines carry
  `depth_format`: temporary pipeline render passes, cached encoder render
  passes, and framebuffers use the actual format, combined formats mirror
  depth load/store ops for stencil, and the render pass cache key includes the
  depth format when depth is used. The encoder requires the depth attachment
  view to cover the format's full aspect and rejects a pipeline whose
  `uses_depth` or `depth_format` disagrees with the active pass. Render graph
  depth resources accept any depth-class format.
- CPU pixel conversion is a pure helper with no device state:
  `texture_convert_pixels(src_format, dst_format, src, dst, width, height)`
  validates non-null buffers, positive dimensions, and formats in the
  8-bit/RGBA32Float range (depth and unknown formats are `InvalidArgument`).
  Same-format conversions copy whole texels (16 bytes per `Rgba32Float` texel,
  4 otherwise). `Rgba32Float` sources and sRGB sources targeting
  `Rgba32Float` are `Unsupported`. UNORM RGBA8/BGRA8 to `Rgba32Float` expands
  each channel with `byte / 255` and reorders BGRA to RGBA. Between 8-bit
  formats, RGBA→RGBA and BGRA→BGRA copy bytes unchanged (sRGB and UNORM are
  never decoded), while mixed RGBA/BGRA pairs swap red and blue.
- Mipmap generation lives on the internal image state and is exposed as
  `Image.generate_mipmaps()`. It validates the live image, rejects
  single-level images with `InvalidArgument`, accepts only RGBA8/BGRA8
  UNORM/sRGB with `Unsupported` otherwise, and requires the
  `vkCmdBlitImage` entry point. Each level 1..N-1 is transitioned from
  `UNDEFINED` to `TRANSFER_DST`, blitted with linear filtering from the
  previous level at halved (minimum 1) dimensions, and transitioned to
  `TRANSFER_SRC` for the next step; the full range then moves to
  `SHADER_READ_ONLY_OPTIMAL` and the image layout is recorded only after the
  transfer fence is verified. Base-level `readback` and `upload` semantics are
  unchanged.
- Device capabilities now report timestamp support and the timestamp period in
  nanoseconds, derived from the physical device limits in the same adapter
  snapshot that fills the other capability fields.
- `GfxGpuTimerState` owns one timestamp query pool (two queries). Creation
  requires a live device, timestamp support, a positive period, and the query
  pool / timestamp / results entry points. `CommandEncoder.start_timer` and
  `end_timer` require a recording encoder outside a render pass, a live timer
  on the same device, and exclusive ownership of one open timer per encoder;
  start records a query reset and a top-of-pipe timestamp write, end records a
  bottom-of-pipe timestamp write and marks the pair as recorded. `GpuTimer.read`
  queries both slots as 64-bit results without the wait bit: an incomplete pair
  or `VK_NOT_READY` is a successful read with `available == false`, and a ready
  pair returns ticks plus elapsed milliseconds from the timestamp period.
- `GfxPostProcessState` embeds a `GfxPipelineState` built from an embedded
  full-screen vertex SPIR-V module (`FULLSCREEN_UV_SPIRV`, a clip-space
  triangle that passes UVs to the fragment stage) and the caller's fragment
  shader and one-set pipeline layout. Creation validates the shader stage,
  device identity, layout set count, and color format (RGBA8/BGRA8
  UNORM/sRGB), uses a temporary shader state that is destroyed and freed after
  pipeline creation, and rolls back the embedded pipeline on failure. `apply`
  validates the encoder (recording, not in a pass), target (live, color-only,
  matching format), and bind group (live, complete, set 0, serial matching),
  then records a complete target pass with clearing disabled, binds the group
  and pipeline, draws three vertices, and ends the pass. Any bind or draw
  failure ends the pass and is recorded on the post-process handle.
- `GfxCommandEncoderState` carries ten `int64` recording counters, zeroed
  when the encoder is initialized. They are incremented only after a command
  has been recorded
  successfully: render passes on `end_render_pass`, draw and indexed-draw
  counts on the draw calls, dispatches, global barriers (including the compute
  barrier helpers), push-constant calls, pipeline bindings, descriptor-set
  bindings (one per set re-bound by `bind_pipeline`, plus each `bind_group`
  after a pipeline is bound), and vertex/index buffer bindings. Failed
  validation returns before any counter changes.
- `internal/vk_ext.nrqba` adds query-pool creation and destruction,
  `vkCmdResetQueryPool`, `vkCmdWriteTimestamp`, `vkGetQueryPoolResults`, and
  `vkCmdBlitImage` entry points with their `@repr(C)` structs and constants;
  the device extension table loads them alongside the existing command
  pointers.
- `nirqoba_graphics.texture` (module version 4) adds `GpuTiming` and
  `convert_pixels`; `nirqoba_graphics.render` (module version 6) adds
  `RenderStats`, `GpuTiming`, `GpuTimer`, `PostProcess`, `empty_render_stats`,
  and `empty_gpu_timing`.

## Resource and pipeline reuse (Phase 7)

- A device-owned default `VkPipelineCache` is created during device
  initialization and destroyed during device teardown. Uncached graphics
  pipeline creation (`Device.create_graphics_pipeline`, material pipelines,
  and post-process pipelines, which share `pipeline_init`) passes it to the
  pipeline build path; caller-supplied `PipelineCache` objects still take
  precedence in the `*_cached` entry points, and `Pipeline.is_cached()` still
  reports only whether the caller supplied a cache. Default-cache creation
  failure is non-fatal: the pointer stays null and uncached creation falls
  back to a transient per-call cache. Compute pipeline creation
  (`pipeline_init_compute`, used by `create_compute_pipeline` and by
  `create_compute_pipeline_cached` without a caller cache) always uses a
  short-lived per-call cache, because measurements on the validated Intel
  driver showed that reusing a non-empty pipeline cache for compute pipelines
  regressed creation from about 2 µs to 50–120 µs per call, while graphics
  pipeline creation improved from 4–5 µs to about 3 µs.
- Fence pooling: `GfxDeviceState` keeps up to `GFX_FENCE_POOL_MAX` (8) created
  fences. `raw_create_fence` takes a pooled fence when one is available and
  creates a new one otherwise. After a wait succeeds (or a non-blocking query
  reports the fence signaled), `raw_recycle_fence` resets the fence and
  returns it to the pool; a reset failure, a full pool, or an invalid device
  destroys the fence instead. Submission-failure paths still destroy their
  fence. Pooled fences are destroyed during device teardown after pending and
  deferred work is drained.
- Render-pass cache: `GfxDeviceState` keeps up to
  `GFX_RENDER_PASS_CACHE_MAX` (8) immutable `VkRenderPass` objects keyed by
  color format, depth presence, color clear flag, and color initial layout
  (plus the depth format, depth clear flag, and depth initial layout when depth
  is used).
  Clear values are not part of the key: they are passed to
  `vkCmdBeginRenderPass` for each pass. Framebuffers are still created per
  pass because they name the specific attachment views. A cache miss with all
  slots full creates a render pass owned by the encoder
  (`GfxEncoderRenderPassEntry.render_pass_owned`), which the encoder destroys
  together with its framebuffers; cached render passes stay alive until
  device teardown and are not evicted.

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
fails with `BackendUnavailable` when its loader, a required instance entry
point, or an adapter is missing. Surface extensions (`VK_KHR_surface` and the
platform's native surface extension, `VK_KHR_win32_surface` on Windows) are
optional at instance creation: when absent, the instance is still usable for
offscreen work and `create_surface` reports `ExtensionUnavailable`.
`BackendKind.Null` is a deterministic, driver-free backend: its instance is
valid, has zero adapters, adapter requests fail with `AdapterUnavailable`, and
surface creation reports `Unsupported`. `BackendKind.Test` is a deterministic,
in-process validation backend: its instance reports one synthetic adapter with
zeroed identity and memory fields, a fixed capability set, and a device whose
buffers, images, and render targets are backed by ordinary host memory. The
test backend validates arguments, ordering, resource lifetimes, and statistics
on the CPU and completes submissions immediately; it executes no GPU work and
never loads a Vulkan driver. `backend_info` reports each compiled-in backend's
kind, name, availability, and reported priority (`Auto` 200, `Vulkan` 100,
`Test` 10, `Null` 0), and `resolve_backend` maps `Auto` to `Vulkan` and
the explicit backend kinds to themselves. On `Test` and `Null`, swapchains,
surfaces, pipeline-cache serialization, anisotropic samplers, and GPU timers
report `Unsupported`; `Test` devices report no swapchain, timeline, or
timestamp capability.

Capability queries are snapshots. A `DeviceCapabilities` value reports API
level, push-constant limit, 2D image limit, color attachment count, and feature
switches discovered from the real adapter/device. Unsupported features report
`false`/zero rather than being assumed. Device creation enables
`VK_KHR_swapchain` only when the physical device reports it, and enables
timeline semaphores only when the instance supports Vulkan 1.2 feature queries
and the physical device reports the feature as supported.

Adapter selection scans adapters in three passes: discrete GPU, integrated GPU,
then any other adapter type, accepting only adapters with a graphics queue.
An explicit index outside `[0, adapter_count)` fails with `InvalidArgument`; an
adapter without a graphics queue fails with `Unsupported`. Queue family
selection prefers a dedicated transfer-only family, otherwise a transfer-capable
family, then the graphics family; compute uses a compute-capable family and
falls back to the graphics family.

## Package distribution

The library is versioned independently (`0.1.0` for the MVP release
candidate). Its `Nirqoba.toml` declares its package name, library entry point,
and dependencies on SDK libraries. A distributor pins a known-compatible
graphics release per compiler/runtime distribution; programs that never import a
graphics module do not link Vulkan or acquire graphics dependencies. The
compiler never silently substitutes the latest release.
