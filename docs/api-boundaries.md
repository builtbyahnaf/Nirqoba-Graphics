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
  native handle, and `Surface` has no window or swapchain responsibilities.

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
- Recording model: `IndexType`, `RenderPassDesc`, `default_render_pass_desc`,
  and `CommandEncoder` via `Device.create_command_encoder()`.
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
- `Pipeline.is_cached()` means a `PipelineCache` was supplied at creation; it
  is not a promise of a cache hit. `Shader.word_count()` and `PipelineCache.size()`
  are diagnostics; `Pipeline.color_format()`, `uses_depth()`, and `topology()`
  report the compiled configuration.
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
- `nirqoba_graphics.render` (module version 3) additionally re-exports `Frame`,
  `Swapchain`, `SwapchainDesc`, `PresentMode`, and `default_swapchain_desc`.
  `nirqoba_graphics.surface` (module version 3) re-exports `Surface`,
  `Swapchain`, `SwapchainDesc`, `PresentMode`, `Frame`, and
  `default_swapchain_desc`. `nirqoba_graphics.texture` (module version 3)
  additionally re-exports `Texture` and `depth_image_desc`.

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

## Compatibility rules

- Within the `0.1.x` line, existing public names and signatures are preserved
  where possible; breaking changes are documented in `CHANGELOG.md`.
- Native backend result codes in `GraphicsError.code` are diagnostic only and
  may vary by driver; branch on `ErrorKind`.
- Capability fields are facts about the opened device, not promises that every
  driver implements optional features. Check them before using optional paths.
