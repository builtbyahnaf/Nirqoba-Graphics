# Public API Boundaries

## Stable public entry points

Consumers may import:

- `nirqoba_graphics` (root package alias, conventionally `gfx`)
- `nirqoba_graphics.core`
- `nirqoba_graphics.render`
- `nirqoba_graphics.buffer`
- `nirqoba_graphics.texture`
- `nirqoba_graphics.shader`
- `nirqoba_graphics.mesh`
- `nirqoba_graphics.material`
- `nirqoba_graphics.compute`
- `nirqoba_graphics.math`
- `nirqoba_graphics.surface`
- `nirqoba_graphics.vulkan` (explicit backend facade)

Each module loads independently. There is no package-level `init()`: a module's
top-level declarations are constants, types, or functions that run only when a
program calls them.

## Internal boundary

`nirqoba_graphics.internal` and every file under
`lib/nirqoba_graphics/internal/` are implementation details. They are visible to
the compiler because Nirqoba resolves imports at module granularity, but they
carry no compatibility promise, may change in any release, and must not be
imported by applications. Backend-specific structs, handles, PFN types, and
Vulkan constants live here or in `vulkan.nrqba` only.

## What the public API must not expose

- Vulkan `Vk*` handles, `VkResult` codes, PFN pointer types, or extension strings
  outside `nirqoba_graphics.vulkan` and the capability/error snapshots explicitly
  designed for diagnostics.
- Platform window handles as a required part of device creation. Window creation
  stays in `win32`; `Instance.create_surface` accepts only an opaque `ptr void`
  native handle (an `HWND` on Windows), and `Surface` has no window or swapchain
  responsibilities. Only the private `internal/platform.nrqba` boundary
  interprets that handle; public and other internal modules stay
  platform-neutral. Platform support and the requirements for adding another
  window system are documented in `docs/platform-support.md`.

## Lifecycle handles

`Instance`, `Adapter`, `Device`, `Queue`, and `Surface` are declared in the root
package. Submodules alias these types for annotations; static entry points stay
on the root classes (`gfx.Instance.create()`, `gfx.Instance.create_with(backend)`)
and submodules add convenience wrappers (`ncore.create_instance()`,
`nvk.create_instance()`). A `GraphicsError` returned by `last_error()` or
`wait_idle()` uses stable `ErrorKind`; `code` is diagnostic.

Parent-before-child destruction is an explicit contract. Each handle's `Drop`
runs its own `destroy()`; dependents must therefore be declared after their
parent so automatic cleanup runs child-first. `Queue` and `Surface` never own
the device or instance that produced them.
- Implicit GPU work in constructors of unrelated objects. Constructing a
  `Device` does not create a surface; constructing a `Surface` does not create a
  swapchain; constructing a `CommandEncoder` does not submit work.

## Resource handles

`Buffer`, `Image`, `ImageView`, and `Sampler` live in the root package with
backend-independent descriptors (`BufferDesc`, `ImageDesc`, `SamplerDesc`).
`nirqoba_graphics.buffer` aliases the buffer types and exposes `buffer_desc`;
`nirqoba_graphics.texture` aliases the image/view/sampler types and exposes
`image_desc` and `default_sampler_desc`. Static entry points stay on `Device`:
`create_buffer`, `create_image`, `create_sampler`, `deferred_resource_count`,
`process_deferred`, `flush_deferred`, and `resource_stats`.

- Creation never returns a nullable handle; a rejected descriptor yields an
  invalid handle whose `last_error()` reports why.
- `create_view()` is called on a live `Image`; a destroyed or invalid image
  yields an invalid view with `InvalidState`.
- Byte-buffer parameters are `borrow ptr uint8` (input) or
  `borrow mut ptr uint8` (output); null data or zero size is `InvalidArgument`.
- `destroy()` is idempotent. Destroying a resource with pending GPU work
  invalidates the handle immediately and defers native release until
  completion is verified; applications can call `Device.process_deferred()` or
  `Device.flush_deferred()` to reclaim earlier.
- No Vulkan memory-type indices, `VkFormat`, or sample-count enums appear in
  public signatures; `memory_type_index()` is a diagnostic integer and
  capability checks should use `is_host_visible()` / `is_device_local()`.

## Shader, pipeline, binding, and command handles

`Shader`, `BindGroupLayout`, `PipelineLayout`, `BindGroup`, `PipelineCache`,
`Pipeline`, and `CommandEncoder` are declared in the root package with
backend-independent descriptors and enums:

- Shader input: `ShaderStage`, `Device.create_shader(path)` and
  `Device.create_shader_from_bytes(stage, data, size)`.
- Binding model: `DescriptorKind`, `DescriptorBindingDesc`,
  `BindGroupLayoutDesc`, `BindGroupLayout`,
  `empty_bind_group_layout_desc`, `bind_group_layout_add_binding`;
  `PipelineLayout` via `Device.create_pipeline_layout` and the `_1`/`_2`/`_3`
  set-layout variants; `BindGroup` via
  `Device.create_bind_group(layout, set_index)` with `update_buffer`,
  `update_image`, `update_sampler`, `update_image_sampler`, `is_complete`.
- Pipeline model: `PrimitiveTopology`, `CullMode`, `FrontFace`,
  `VertexFormat`, `VertexBindingDesc`, `VertexAttributeDesc`,
  `PipelineDesc`, `default_pipeline_desc`, `vertex_binding_desc`,
  `vertex_attribute_desc`, `pipeline_desc_add_vertex_binding`,
  `pipeline_desc_add_vertex_attribute`; `Pipeline` via
  `Device.create_graphics_pipeline` and `create_graphics_pipeline_cached`;
  `PipelineCache` via `Device.create_pipeline_cache` and
  `Device.load_pipeline_cache` (`save`, `size`).
- Compute model: `storage_buffer_desc(size)` and
  `create_storage_buffer(device, size)` describe and allocate host-visible
  storage buffers; `Device.create_compute_pipeline(shader, layout)` and
  `create_compute_pipeline_cached(shader, layout, cache)` create `Pipeline`
  handles from a `ShaderStage.Compute` module and a `PipelineLayout` whose
  push-constant range covers compute; `Pipeline.is_compute()` distinguishes
  compute pipelines. `CommandEncoder.dispatch(x, y, z)` records a compute
  dispatch outside any render pass after a compute pipeline and all required
  descriptor sets are bound. `CommandEncoder.compute_barrier()` orders earlier
  compute writes before later compute reads and writes;
  `CommandEncoder.compute_to_graphics_barrier()` makes compute writes visible
  to vertex and fragment shader reads. `nirqoba_graphics.compute` (module
  version 3) re-exports these types and wraps storage buffers, bind-group
  layout entries, compute pipelines, dispatch, barriers, and
  `readback_storage_buffer(buffer, out_data, size)`.
- Recording model: `IndexType`, `RenderPassDesc`, `default_render_pass_desc`,
  and `CommandEncoder` via `Device.create_command_encoder()`. Graphics
  pipelines bind inside a render pass with bind groups recorded before or
  after the pipeline. Compute pipelines bind, accept bind groups, push
  constants, dispatch, and record barriers only outside render passes; no
  compute recording call is valid while a render pass is active. Dispatch
  requires a live compute pipeline, nonzero group counts, and complete,
  serial-matched bind groups; it rejects graphics pipelines and missing sets.
  Barriers are coarse global memory barriers and require only a recording
  encoder outside a render pass.
- `nirqoba_graphics.render` (module version 2) re-exports `GraphicsError`,
  `ErrorKind`, `DeviceCapabilities`, `IndexType`, `RenderPassDesc`,
  `CommandEncoder`, and `default_render_pass_desc()`.
  `nirqoba_graphics.shader` (module version 3) re-exports the shader, binding,
  and pipeline descriptor types and helpers. Static entry points stay on
  `Device`; submodules alias types and add helper wrappers only.

Boundary contracts:

- Descriptor structs are plain value types with fixed-capacity arrays (4
  vertex bindings, 8 vertex attributes, 8 bindings per bind group layout, and
  3 descriptor sets per pipeline layout, filled through the helper functions).
  The fixed limits are part of this release; exceeding them is rejected with
  `InvalidArgument` when a descriptor is built or passed to creation.
- Byte buffers use `borrow ptr uint8` for input; `push_constants` requires
  4-byte-aligned offset/size within the bound pipeline's push-constant size.
- Resource handles passed to `BindGroup.update_*` and `CommandEncoder.bind_*`
  are borrowed non-owning references; the caller keeps ownership and must keep
  the resource alive until the submitted work has completed. Destroying a
  referenced resource invalidates later encoder validation for it.
- `CommandEncoder` never submits in `create_command_encoder`; recording calls
  do not touch the GPU. Submission happens only through `submit`,
  `submit_and_wait`, or implicitly in `destroy` after `submit` without `wait`
  (which blocks on the fence before releasing).
- `Pipeline.is_cached()` means a `PipelineCache` was supplied by the caller at
  creation; it is not a promise of a cache hit. Internal reuse (the device's
  default graphics pipeline cache, pooled fences, and cached render passes) is
  not observable through the public API. `Shader.word_count()` and `PipelineCache.size()`
  are diagnostics; for graphics pipelines `Pipeline.color_format()`,
  `uses_depth()`, and `topology()` report the compiled configuration, while
  compute pipelines report `is_compute() == true` and inert defaults for those
  graphics-only queries.
- No `Vk*` type, `VkFormat`, `VkShaderStageFlagBits`, or descriptor-set-layout
  handle appears in these public signatures.

## Swapchain, frame, and texture handles

`Surface`, `Swapchain`, `Frame`, and `Texture` live in the root package with
backend-independent descriptors and enums:

- Presentation: `PresentMode` (FIFO, Immediate, Mailbox), `SwapchainDesc`,
  `default_swapchain_desc(width, height)`, `Device.create_swapchain(surface,
  desc)`, and `Swapchain` (`is_valid`, `last_error`, `width`, `height`,
  `format`, `present_mode`, `image_count`, `frames_in_flight`, `is_minimized`,
  `recreate`, `acquire_frame`, `destroy`). FIFO is the only implemented mode;
  Immediate and Mailbox yield an invalid swapchain with `Unsupported`.
- Frames: `Swapchain.acquire_frame()` returns a `Frame` carrying
  `is_valid`, `last_error`, `image_index`, `width`, `height`, `present`, and
  `destroy`. Frames must be destroyed or dropped before the `Swapchain` and
  `Device`; an acquired frame destroyed or dropped without a prior `present`
  is presented implicitly.
- Frame rendering: `CommandEncoder.begin_render_pass_frame(frame, desc)` and
  `begin_render_pass_frame_with_depth(frame, depth_view, desc)` record into
  the acquired swapchain image; `RenderPassDesc.use_depth` must match the
  entry point and `default_render_pass_desc()` defaults to depth enabled.
- Textures: `Device.create_texture(desc, pixels, byte_count, sampler)` and
  `Texture` (`upload`, `bind`, `width`, `height`, `format`, `destroy`).
  `texture.depth_image_desc(width, height)` builds a Depth32Float image
  descriptor, and `Device.create_depth_image(width, height)` creates a depth
  `Image` directly.
- `nirqoba_graphics.render` (module version 5) re-exports `GraphicsError`,
  `ErrorKind`, `DeviceCapabilities`, `IndexType`, `RenderPassDesc`,
  `RenderTarget`, `RenderTargetDesc`, `CommandEncoder`, `Frame`, `Swapchain`,
  `SwapchainDesc`, `PresentMode`, `RenderGraph`, `GraphResourceKind`,
  `GraphImageLayout`, `GraphResourceDesc`, `GraphPassDesc`, and
  `GraphTransition`, plus wrappers `default_render_pass_desc`,
  `default_render_target_desc`, `render_target_desc`,
  `default_swapchain_desc`, `create_render_graph`, `graph_resource_desc`,
  `graph_pass_desc`, `graph_pass_desc_set_color`, and
  `graph_pass_desc_add_read`. Depth-attachment and explicit-dependency
  helpers (`graph_pass_desc_set_depth`, `graph_pass_desc_add_dependency`) are
  available on the root module only.
  `nirqoba_graphics.surface` (module version 3) re-exports `Surface`,
  `Swapchain`, `SwapchainDesc`, `PresentMode`, `Frame`, and
  `default_swapchain_desc`. `nirqoba_graphics.texture` (module version 3)
  exports the image, view, sampler, and `Texture` types plus `image_desc`,
  `default_sampler_desc`, and `depth_image_desc`.

Boundary contracts:

- A swapchain generation advances on every successful recreation (including
  minimize/restore transitions). A `Frame` acquired before a recreation reports
  `is_valid() == false`; `present()` returns `InvalidState` without presenting,
  and an encoder bound to that frame rejects `submit()` with `InvalidState`.
  `Frame.destroy()` on such a stale frame does not present it.
- Frame extents are the swapchain's current client extent, not the requested
  window size; on Win32 the surface's current extent wins. `recreate` accepts
  non-negative sizes and reports `InvalidArgument` for negative values.
- `Texture.upload` replaces the full base-level image and reports
  `InvalidArgument` for null or wrongly sized data; `Texture.bind` requires a
  combined-image-sampler binding at the given index and reports `InvalidState`
  after destruction.
- `Swapchain` images are color attachments only; there is no public readback
  of presented swapchain images.
- No `VkSwapchainKHR`, `VkImage`, `VkSemaphore`, or `VkFence` appears in these
  public signatures.

## Camera, render target, render graph, and scene handles

- Camera and transform math (root module, re-exported by
  `nirqoba_graphics.math`): `Quat` (`quat_identity`, `quat_from_axis_angle`,
  `quat_conjugate`, `quat_normalize`, `quat_mul`, `quat_rotate_vec3`,
  `quat_to_mat4`), `Transform` (`transform_identity`,
  `transform_from_position`, `transform_from_rotation`, `transform_from_trs`,
  `transform_to_matrix`, `transform_point`, `transform_direction`,
  `transform_mul`), `mat4_ortho_vk`, and `Camera` (`camera_perspective`,
  `camera_perspective_look_at`,
  `camera_orthographic_look_at(eye, target, up, view_height, aspect, near_z,
  far_z)`, `camera_view`, `camera_projection`, `camera_view_projection`,
  `camera_is_valid`). `nirqoba_graphics.math` (module version 2) also
  re-exports `Vec3`, `Vec4`, and `Mat4` from `math3d` and wraps the matrix
  helpers.
- Render targets: `RenderTargetDesc { width, height, color_format, has_depth,
  depth_format }`, `default_render_target_desc()`,
  `render_target_desc(width, height, color_format, with_depth)`,
  `Device.create_render_target(desc)` and
  `Device.create_render_target_with_sampler(desc, sampler)`, plus
  `RenderTarget` methods `is_valid`, `last_error`, `width`, `height`,
  `color_format`, `depth_format`, `has_depth`, `upload_color`, `read_color`,
  `read_depth`, `bind_color_texture(group, binding)`, and `destroy`. A target
  created with depth owns two images, two views, and one sampler; without
  depth it owns one image, one view, and one sampler.
- Render graph (CPU-only; no device parameter): `RenderGraph.create()`,
  `is_valid`, `last_error`, `resource_count`, `pass_count`, `is_compiled`,
  `resource_desc(index)`, `add_resource`, `add_color_resource`,
  `add_depth_resource`, `add_texture_resource`, `add_pass`, `compile`,
  `execution_order(index)`, `pass_dependency_count(pass)`,
  `pass_dependency(pass, index)`, `transition_count`, `transition(index)`,
  `destroy`. Descriptor types `GraphResourceDesc`, `GraphPassDesc`, and
  `GraphTransition` and helpers `graph_resource_desc`, `graph_pass_desc`,
  `graph_pass_desc_set_color`, `graph_pass_desc_set_depth`,
  `graph_pass_desc_add_read`, `graph_pass_desc_add_dependency` are on the
  root module; the `render` submodule exposes the subset listed above.
- Vertex layouts and scene helpers (root module; layout helpers also in
  `nirqoba_graphics.mesh`): `VertexLayoutDesc`, `default_vertex_layout_desc`,
  `vertex_format_size`, `vertex_layout_add_attribute`,
  `vertex_layout_is_valid`, the four layout presets,
  `pipeline_desc_apply_vertex_layout`, `MaterialParams`,
  `default_material_params`, `material_params_write`, `mat4_write`,
  `vec4_write`, `scene_mvp`, `scene_write_push_constants`,
  `scene_write_camera_model`, `quad_2d_matrix`,
  `sprite_write_push_constants`, `create_quad_mesh`, and `draw_scene_mesh`.
- `Mesh` (`nirqoba_graphics.mesh`, module version 2): `Mesh.create`,
  `Mesh.create_indexed`, `is_valid`, `last_error`, `vertex_count`,
  `index_count`, `vertex_stride`, `topology`, `index_type`, `is_indexed`,
  `bind`, `draw`, `draw_instanced`, `destroy`, and scope `Drop`. Wrappers
  `create_mesh`, `create_indexed_mesh`, and `create_quad_mesh` mirror the
  constructors.
- `Material` (`nirqoba_graphics.material`, module version 2):
  `Material.create`, `Material.create_textured`, `is_valid`, `last_error`,
  `params`, `set_params`, `set_albedo`, `bind`, `create_pipeline`, `destroy`,
  and scope `Drop`. Wrappers `create_material` and `create_textured_material`
  mirror the constructors.
- `nirqoba_graphics.render` (module version 5) re-exports `RenderTarget`,
  `RenderGraph`, and related types; `Mesh` and `Material` are exported by
  their own submodules and the root module.

Boundary contracts:

- All handles check liveness, destruction, and device ownership; calling a
  method after `destroy()` or after its owning device is destroyed reports
  `InvalidState` (or returns an invalid/placeholder value for accessors), and
  `destroy()` is idempotent. Dependent handles must be destroyed before their
  device; `Device.destroy` waits for idle first.
- `RenderTarget` creation validates positive extent, color/depth format
  compatibility, and sampler settings before allocating GPU resources and
  rolls back partial allocations on failure. `upload_color` requires exactly
  `width * height * 4` bytes; `read_color`/`read_depth` validate buffer sizes,
  and `read_depth` reports `InvalidState` if the target lacks a depth image.
  `read_color` leaves the color
  image shader-readable. `bind_color_texture` requires a live
  combined-image-sampler binding at the given index and rejects depth-format
  views.
- `begin_render_target_pass` requires `RenderPassDesc.use_depth` to match
  `RenderTarget.has_depth()`; a mismatch is `InvalidArgument`.
- `RenderGraph` is a pure planner: it allocates no GPU resources, records no
  commands, inserts no barriers, and never aliases transient resources. Its
  limits are 32 resources, 32 passes, 8 reads and 8 explicit dependencies per
  pass, 320 transitions, and 1024 edges; some explicit counts are capped at
  compile time. `execution_order` returns `-1` and `resource_desc` returns a
  placeholder past the valid range. `add_*` and `add_pass` return `-1` on
  rejection and leave the graph unchanged; a successful call clears the
  stored error. Changing the graph after `compile()` invalidates the compiled
  plan.
- `Mesh.create`/`create_indexed` validate counts, stride, topology, and index
  type before allocating; `bind`/`draw`/`draw_instanced` validate the encoder
  and that vertex (and index) buffers were bound. Empty meshes are rejected.
- `Material.create_textured` requires `byte_count == width * height * 4`;
  `set_albedo` and `set_params` validate before uploading. `Material.bind`
  binds the material's set 0 bind group (combined image sampler and parameter
  uniform buffer); push constants are recorded by the caller or by
  `draw_scene_mesh`. Each material owns
  its pipeline layout, so binding a different material's group with a pipeline
  created from this material reports `InvalidArgument`. Roughness and metallic
  are stored for custom shaders; the built-in shader does not use them and
  performs no alpha blending.
- No `Vk*` type appears in any of these public signatures. Vulkan-specific
  concepts remain confined to `nirqoba_graphics.vulkan`.

## Texture utilities, post-processing, statistics, and timing handles

- CPU conversion: `texture_convert_pixels(src_format, dst_format, src, dst,
  width, height) -> GraphicsError` on the root module and
  `convert_pixels(...)` in `nirqoba_graphics.texture`. Buffers are borrowed
  `uint8` pointers, dimensions are in pixels, and the function performs no
  device calls and allocates no memory.
- Mipmaps: `Image.generate_mipmaps() -> GraphicsError` on the root `Image`
  handle. `Image.mip_levels()` reports the chain length; `Image.readback`
  remains base-mip only.
- Render statistics: `RenderStats { render_passes, draw_calls,
  indexed_draw_calls, dispatches, barriers, push_constant_calls,
  pipeline_bindings, descriptor_bindings, vertex_buffer_bindings,
  index_buffer_bindings }`, `empty_render_stats()`, and
  `CommandEncoder.stats() -> RenderStats`. These are counts of commands the
  encoder recorded without error, not GPU performance counters.
- GPU timing: `GpuTiming { available, start_ticks, end_ticks, elapsed_ms }`,
  `empty_gpu_timing()`, `DeviceCapabilities.supports_timestamps` and
  `timestamp_period_ns`, `Device.create_gpu_timer() -> GpuTimer`, and
  `GpuTimer` (`is_valid`, `last_error`, `read() -> GpuTiming`, `destroy`,
  scope `Drop`). `CommandEncoder.start_timer(timer)` and
  `CommandEncoder.end_timer(timer)` record one pair outside render passes.
- Post-processing: `Device.create_post_process(fragment_shader,
  pipeline_layout, color_format) -> PostProcess` and `PostProcess`
  (`is_valid`, `last_error`, `color_format`, `apply(encoder, target,
  bind_group)`, `destroy`, scope `Drop`).
- `nirqoba_graphics.texture` (module version 4) re-exports `GpuTiming` and
  wraps `convert_pixels`. `nirqoba_graphics.render` (module version 6)
  re-exports `RenderStats`, `GpuTiming`, `GpuTimer`, and `PostProcess` and
  wraps `empty_render_stats()` and `empty_gpu_timing()`.

Boundary contracts:

- `texture_convert_pixels` rejects null pointers, non-positive dimensions,
  and formats outside RGBA8/BGRA8 UNORM/sRGB and `Rgba32Float` with
  `InvalidArgument`. Same-format conversions copy texels; `Rgba32Float`
  sources targeting another format, and sRGB sources targeting
  `Rgba32Float`, are `Unsupported`. 8-bit conversions only copy bytes or swap
  red and blue and never decode sRGB. `src` and `dst` must not overlap.
- `Image.generate_mipmaps` requires a live image with `mip_levels > 1`
  (`InvalidArgument`) in an 8-bit RGBA8/BGRA8 UNORM or sRGB format
  (`Unsupported` otherwise) and a device with `vkCmdBlitImage`; it blocks until
  the transfer completes and leaves the image shader-readable. Other methods
  keep their existing base-mip behavior, and `Image.readback` does not read
  generated upper levels.
- `RenderStats` counters are per encoder, start at zero, advance only for
  commands recorded without error, and never change on a failed command.
  `stats()` remains readable after `end`, submission, and `destroy()`, and
  returns zeroes for a handle without encoder state (for example a failed
  creation).
- `GpuTimer.read()` never blocks: it returns `available == false` with no
  error until a recorded pair has been submitted and its results are ready,
  and `available == true` with raw ticks and non-negative `elapsed_ms`
  afterwards. Calling it on a destroyed timer returns unavailable with
  `InvalidState`. Timers are single-use per recorded pair until started again;
  a timer cannot be shared across devices, a second timer cannot start while
  one is open on the encoder, and `end_timer` must name the timer that was
  started. Pairs cannot be recorded inside a render pass or on a non-recording
  encoder. Timestamp support must be reported by the device.
- `PostProcess` requires a live fragment-stage shader on the same device, a
  live pipeline layout with exactly one set layout, and an RGBA8/BGRA8
  UNORM/sRGB color format. `apply` requires a recording encoder outside a
  render pass, a live color-only target of the same format, and a live,
  complete set 0 bind group whose layout serial matches the post-process
  pipeline. `apply` records a complete target pass the caller does not end;
  the caller ends and submits the encoder. Only a full-screen triangle with
  the caller's fragment shader is provided; there is no blending, vertex
  input, depth, or pixel readback implied by `apply`.
- `nirqoba_graphics.texture` (module version 4) and
  `nirqoba_graphics.render` (module version 6) only alias types and add
  wrappers; `create_gpu_timer` and `create_post_process` stay on `Device`. No
  `VkQueryPool`, `VkPipeline`, or other `Vk*` type appears in these public
  signatures.

## Compatibility rules

- Within the `0.1.x` line, existing public names and signatures are preserved
  where possible; breaking changes are documented in `CHANGELOG.md`.
- Native backend result codes in `GraphicsError.code` are diagnostic only and
  may vary by driver; branch on `ErrorKind`.
- Capability fields are facts about the opened device, not promises that every
  driver implements optional features. Check them before using optional paths.
