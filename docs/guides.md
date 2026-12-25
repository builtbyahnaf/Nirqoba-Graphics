# Shader and Resource Usage Guides

These guides show the intended workflows of Nirqoba Graphics `0.1.0` for
Windows x64 + Vulkan. Every API used here is declared in
`docs/api-reference.md`. The tests named in each section are the executable
reference for the exact behavior.

## Shaders

### Loading precompiled SPIR-V

Nirqoba Graphics loads precompiled SPIR-V binaries. There is no GLSL or HLSL
compiler in the library or in the test pipeline; compile shaders offline with
your own toolchain and ship the `.spv` files.

```nirqoba
var gfx.Shader vs = device.create_shader("shaders/sprite.vert.spv");
var gfx.Shader fs = device.create_shader("shaders/sprite.frag.spv");
```

- `Device.create_shader(path)` reads a binary file relative to the process
  working directory. Run examples and applications from the directory that
  contains their `shaders/` folder.
- `Device.create_shader_from_bytes(stage, data, size)` loads a module already
  in memory.
- Every module must be valid SPIR-V with a single entry point named `main`
  (the committed fixtures target SPIR-V 1.5 and core Vulkan 1.0 capabilities).
- The supplied `ShaderStage` must match the module's execution model. A
  mismatched stage is `InvalidArgument`; a missing, unreadable, truncated, or
  bad-magic file is `ShaderLoadFailed` with a nonzero `code` in
  `last_error()`; a module with an execution model the library does not bind
  (for example `unsupported_stage.spv`) is `Unsupported`.
- `Shader.stage()` and `Shader.word_count()` expose the loaded stage and SPIR-V
  word count. A shader may be shared by many pipelines as long as it outlives
  them.

Do not confuse the repository's `tools/make_spirv.py` with a supported shader
compiler. It is a test-asset generator that assembles the committed fixtures
under `tests/shaders/` and the two example shader pairs.

### Descriptor sets and bind groups

A shader interface is declared with a bind group layout and a pipeline layout:

```nirqoba
var gfx.BindGroupLayoutDesc bgl_desc = gfx.empty_bind_group_layout_desc();
gfx.bind_group_layout_add_binding(
    &bgl_desc, 0 as uint32,
    gfx.DescriptorKind.CombinedImageSampler, gfx.ShaderStage.Fragment
);
var gfx.BindGroupLayout bgl = device.create_bind_group_layout(bgl_desc);
// One descriptor set (set 0) plus an 80-byte push-constant range.
var gfx.PipelineLayout pl = device.create_pipeline_layout_1(&bgl, 80 as uint32);

var gfx.BindGroup group = device.create_bind_group(&pl, 0 as uint32);
let gfx.GraphicsError bound = texture.bind(&group, 0 as uint32);
```

Rules and limits:

- A layout holds at most 8 bindings. `bind_group_layout_add_binding` appends
  them; entries past capacity are ignored.
- Supported descriptor kinds are `UniformBuffer`, `StorageBuffer`,
  `SampledImage`, `Sampler`, and `CombinedImageSampler`. `StorageImage` is
  rejected with `Unsupported`.
- A pipeline layout has no sets (`create_pipeline_layout(push_size)`), or 1, 2,
  or 3 sets (`create_pipeline_layout_1`, `_2`, `_3`). Set indices are 0, 1, 2
  in that order.
- Create one bind group per set with `device.create_bind_group(&layout,
  set_index)`, then populate every declared binding with the matching updater:
  - `update_buffer(binding, &buffer, offset, range)` for uniform/storage
    buffers. Uniform bindings require a `Uniform` buffer, storage bindings
    require a `Storage` buffer. `offset + range` must fit the buffer; a `range`
    of 0 means "from offset to the end" (the tests pass offset 0, range 0 for
    the whole buffer).
  - `update_image_sampler(binding, &view, &sampler)` for
    `CombinedImageSampler`.
  - `update_image` and `update_sampler` for separate `SampledImage`/`Sampler`
    bindings.
- Depth-format image views are rejected for image bindings. A bind group is
  usable only when `is_complete()` is true, i.e. every declared binding has
  been populated.
- Record `enc.bind_group(set_index, &group)` before the draw or dispatch.
  Binding a group for a set the bound pipeline layout does not have, or a
  mismatched group, fails with `InvalidArgument`/`InvalidState`.

### Graphics pipelines

`default_pipeline_desc()` starts with `TriangleList`, cull `None`,
`CounterClockwise` front face, depth test/write off, and `Rgba8Unorm` color.
A minimal 2D pipeline matching the sprite shaders and unit quad:

```nirqoba
var gfx.PipelineDesc pipe_desc = gfx.default_pipeline_desc();
gfx.pipeline_desc_apply_vertex_layout(
    &pipe_desc, gfx.vertex_layout_position_uv()
);
pipe_desc.cull_mode = gfx.CullMode.None;
pipe_desc.color_format = swap.format(); // must match the pass attachment
var gfx.Pipeline pipeline = device.create_graphics_pipeline(
    &pl, &vs, &fs, pipe_desc
);
```

- `pipeline_desc_apply_vertex_layout` adds binding 0 with the layout's stride
  and copies its attributes. For custom interleaved vertices, build the layout
  with `default_vertex_layout_desc()` and `vertex_layout_add_attribute` or use
  the explicit `vertex_binding_desc` / `vertex_attribute_desc` /
  `pipeline_desc_add_vertex_*` helpers. Limits are 4 bindings and 8 attributes.
- The pipeline's `color_format` must equal the render pass color attachment
  format (swapchain `format()` for frame passes, target `color_format()` for
  target passes, `Rgba8Unorm` for the image-view render pass variants).
- `Pipeline.uses_depth()` reflects `PipelineDesc.depth_test`. `bind_pipeline`
  inside a pass requires `pipeline.uses_depth() == pass_desc.use_depth` and,
  when both use depth, `pipeline.depth_format()` must equal the pass's depth
  attachment format (`Depth32Float`, `Depth24UnormStencil8`, or
  `Depth32FloatStencil8`); otherwise it fails with `InvalidArgument`. A
  depth-tested pipeline needs a pass and target/frame with a depth attachment;
  a color-only pass needs `use_depth = false` and a pipeline created with
  `depth_test = false`. Set `PipelineDesc.depth_format` to match the depth
  target's format; the default is `Depth32Float`.
- Topologies are `TriangleList`, `TriangleStrip`, `LineList`, and `PointList`.
  Cull modes are `None`, `Front`, `Back`; front face is `Clockwise` or
  `CounterClockwise`.

### Push constants

Push constants are raw bytes recorded with `enc.push_constants(offset, size,
data)`. The layout's `push_constant_size` is the contract with the shaders.

> **Important:** Set the pipeline layout's `push_constant_size` to at least the
> static push-constant range used by the shaders bound to it. The library does
> not inspect shader push-constant use to reject an undersized layout. On the
> validated Intel driver, creating a pipeline whose shader writes beyond the
> layout's push range corrupted driver memory and crashed at process exit. The
> larger-layout case (for example a 4-byte compute layout used with a shader
> that uses no push constants) is safe.

Recording rules, checked by the tests: `offset` and `size` must be multiples of
4, `size` must be nonzero, `offset + size` must fit the bound pipeline layout,
and the encoder must be inside an active render pass for graphics pipelines or
outside one for compute pipelines.

Helpers for the built-in shader interfaces:

| Helper | Layout written |
| --- | --- |
| `scene_mvp(camera, model)`, `scene_write_push_constants(mvp, model, out)`, `scene_write_camera_model(camera, model, out)` | 128 bytes: column-major `mvp` at byte 0, `model` at byte 64 |
| `quad_2d_matrix(x, y, width, height)`, `sprite_write_push_constants(transform, tint, out)` | 80 bytes: column-major `mat4` at byte 0, `vec4` tint at byte 64 |
| `mat4_write(m, out, offset)`, `vec4_write(v, out, offset)` | 16 floats (64 bytes) or 4 floats (16 bytes) at the given float index |
| `material_params_write(params, out, offset)` | 8 floats: base color rgba, roughness, metallic, emissive, 1.0 |

### Compute pipelines

```nirqoba
var gfx.Shader sh_fill = device.create_shader("tests/shaders/compute_fill.spv");
var gfx.Pipeline p_fill = device.create_compute_pipeline(&sh_fill, &pl_compute);
```

A compute pipeline takes a compute-stage shader and a pipeline layout, with no
graphics state. `create_compute_pipeline_cached(&sh, &layout, &cache)` uses a
pipeline cache. `Pipeline.is_compute()` distinguishes compute pipelines.

### Pipeline caches

`Device.create_pipeline_cache()` creates an empty cache,
`load_pipeline_cache(path)` loads a serialized one, and `cache.save(path)`
writes the current blob (check the returned `GraphicsError`).
`create_graphics_pipeline_cached` and `create_compute_pipeline_cached` take the
cache as an explicit argument. Measured on the validated Intel adapter,
uncached graphics pipeline creation with the library's internal reuse path
matches cached creation at about 3 microseconds; the tests exercise cached and
uncached pipelines through readback. The test backend rejects cache
serialization with `Unsupported`.

### Committed shader fixtures

These modules live in `tests/shaders/` (the examples keep their own copies).
`tests/fixtures_graphics.nrqba` loads every fixture and checks its stage and
interface behavior.

| Fixture | Stage | Interface |
| --- | --- | --- |
| `fullscreen.vert.spv` | Vertex | Full-screen triangle generated from `gl_VertexIndex`; no vertex buffer, no push constants, no descriptors. |
| `fullscreen_uv.vert.spv` | Vertex | Full-screen triangle with UV output at location 0; no push constants. |
| `solid.frag.spv` | Fragment | Writes one constant RGBA color; no push constants or descriptors. |
| `color.vert.spv`, `color.frag.spv` | Vertex, Fragment | Vertex input location 0 `vec3` position and location 1 `vec3` color; `color.frag` outputs the interpolated color; no descriptors. |
| `uniform.frag.spv` | Fragment | Reads a `vec4` from a uniform buffer at set 0, binding 0. |
| `push.frag.spv` | Fragment | Reads a `vec4` from a 16-byte push-constant block at offset 0. |
| `texture.frag.spv` | Fragment | Samples a combined image sampler at set 0, binding 0 with input UV at location 0; no push constants. Use with `fullscreen_uv.vert.spv`. |
| `mesh.vert.spv`, `mesh.frag.spv` | Vertex, Fragment | `mesh.vert` takes location 0 `vec3` position, location 1 `vec2` uv, location 2 `vec3` normal and consumes 128 bytes of push constants (`mvp` at 0, `model` at 64); `mesh.frag` samples a combined image sampler at set 0, binding 0. Used with `vertex_layout_position_uv_normal()`. |
| `sprite.vert.spv`, `sprite.frag.spv` | Vertex, Fragment | `sprite.vert` takes location 0 `vec3` position and location 1 `vec2` uv and consumes 80 bytes of push constants (`mat4 transform` at 0, `vec4 tint` at 64), writing clip-space positions directly; `sprite.frag` multiplies the sampled texture by the tint (combined image sampler at set 0, binding 0). |
| `material.frag.spv` | Fragment | Set 0 binding 0 is the albedo combined image sampler; set 0 binding 1 is a uniform block with `base_color` at offset 0 and extras (roughness, metallic, emissive, 1.0) at offset 16. Inputs are uv at location 0 and normal at location 1. Use with `mesh.vert.spv` and the material layout. Lighting is `albedo * base_color * (0.25 + 0.75 * max(dot(n, (0,0,1)), 0)) + albedo * base_color * emissive`. |
| `explicit_lod.frag.spv` | Fragment | Samples a combined image sampler at set 0, binding 0 at an explicit LOD supplied as a 4-byte float push constant at offset 0. Use with `fullscreen_uv.vert.spv`; this is how tests probe non-base mip levels. |
| `compute_fill.spv` | Compute | Set 0 binding 0 is a storage buffer of float; a 4-byte float push constant at offset 0 is an addend. Local size is (4, 1, 1); each invocation writes `float(index) + addend`. |
| `compute_double.spv` | Compute | Set 0 binding 0 is a storage buffer of float; doubles each element in place. No push constants. Local size is (4, 1, 1). |
| `storage.frag.spv` | Fragment | Reads element 0 of a read-only storage buffer at set 0, binding 0 and outputs `vec4(value, 0, 0, 1)`. No push constants. Use with a full-screen vertex shader. |
| `unsupported_stage.spv` | Rejected | Fixture that must fail shader loading with `Unsupported`; not usable in a pipeline. |

`examples/rotating_cube/shaders/` contains `mesh.vert.spv` and
`mesh.frag.spv`; `examples/2d_sprites/shaders/` contains `sprite.vert.spv` and
`sprite.frag.spv`. Those four files are the only shaders the examples load.

## Buffers and transfers

```nirqoba
var gfx.BufferDesc desc = gfx.buffer_desc(
    1024 as uint64, gfx.BufferKind.Uniform, true
);
var gfx.Buffer buffer = device.create_buffer(desc);
let gfx.GraphicsError up = buffer.upload(bytes, 1024 as uint64);
```

- `BufferDesc.size` is always bytes. `kind` selects usage (`Vertex`, `Index`,
  `Uniform`, `Storage`, `Staging`); `host_visible` requests host-accessible
  coherent memory. Staging buffers are always host visible.
- Resources are suballocated from per-memory-type pools (resources at or above
  the dedicated threshold use a dedicated allocation). The adapter's actual
  choice is reported by `memory_type_index()`, `memory_alignment()`,
  `is_host_visible()`, and `is_device_local()`. On the validated UMA adapter,
  even device-local requests received host-visible coherent device-local memory
  (type index 1), so transfers take the direct path there. Do not assume that
  on every GPU; check the query methods or rely on `upload`/`download`.
- Host access: `map()` maps the whole buffer; `write(offset, data, size)` and
  `read(offset, out, size)` require an active mapping, reject null, zero size,
  and out-of-range spans with `InvalidArgument`, and report `InvalidState` when
  unmapped. `unmap()` is idempotent.
- Synchronous `upload`/`download` do not require `map()`. They require `size`
  to equal the buffer size and use direct memory only when the selected memory
  is host visible; otherwise they stage through an internal host-visible
  allocation and a one-time transfer command buffer.
- `upload_async(data, size)` always uses an upload submission. If the buffer is
  destroyed while that work is pending, the handle becomes invalid immediately
  and its native objects are parked until completion. Call
  `device.process_deferred()` to reap completed work without blocking,
  `device.flush_deferred()` to wait and reap, or `device.deferred_resource_count()`
  to inspect the queue. `Device.destroy()` waits and releases everything.
- `create_storage_buffer(&device, size)` (root or `compute` submodule) creates a
  host-visible `Storage` buffer with a size that must be a nonzero multiple of
  4. Use `Buffer.download` or `compute.readback_storage_buffer` to read results.
- `readback_buffer_desc(size)` / `create_readback_buffer(&device, size)` create
  an explicit `Readback` buffer: a transfer destination in coherent
  host-visible memory intended for GPU readback copies. `kind()` reports
  `BufferKind.Readback`, mapping and `download` work as for other host-visible
  buffers, and the size must be non-zero.
- Internal staging allocations are not reported in `ResourceStats`.

Memory pool policy and statistics:

```nirqoba
var gfx.MemoryPolicy policy = device.memory_policy();
policy.block_bytes = 2097152 as uint64;       // 2 MiB blocks
policy.allow_growth = false;
let gfx.GraphicsError set = device.set_memory_policy(policy);
let gfx.MemoryStats stats = device.memory_stats();
let uint64 released = device.trim_memory();
```

- `default_memory_policy()` returns the 8 MiB / 64 MiB / 16 MiB defaults with
  growth, empty-block retention (one block per pool), and heap-budget checks
  enabled. `set_memory_policy` validates its argument and returns
  `InvalidArgument` (policy unchanged) for a block smaller than 4096 bytes,
  `max_block_bytes` below `block_bytes`, a zero `dedicated_threshold`, or a
  negative `max_empty_blocks`. Changes apply to future blocks only.
- `memory_stats()` exposes committed, live, reserved, peak, free, largest
  free block, fragmentation permille, per-pool block counts, allocation and
  reuse counters, failed allocations, budget rejections, `budget_bytes`
  (effective committed cap), and `heap_bytes` (largest adapter heap). Internal
  staging allocations are included here, unlike `ResourceStats`.
- `trim_memory()` releases every empty pooled block regardless of
  `keep_empty_blocks` and returns the released byte count. Dedicated blocks are
  already released when their resource is destroyed.
- Requests that would exceed the effective budget or heap return
  `OutOfMemory` after empty pooled blocks are reclaimed; a pooled request may
  be served from a smaller page-aligned block as a tight fallback. The test
  backend has no GPU memory pools: `set_memory_policy` returns `Unsupported`
  and `memory_stats()` returns zeroed values.

Related tests: `tests/resources_buffer.nrqba`,
`tests/resources_memory_pool.nrqba`, `tests/resources_deferred.nrqba`,
`tests/resources_errors.nrqba`, `tests/stress_resources.nrqba`.

## Images, samplers, textures, and render targets

### Images and views

```nirqoba
var gfx.Image img = device.create_image(
    gfx.image_desc(8 as int32, 8 as int32, 1 as int32, gfx.ImageFormat.Rgba8Unorm)
);
var gfx.ImageView view = img.create_view();
let gfx.GraphicsError up = img.upload(pixels, 256 as uint64);
```

- Supported formats: `Rgba8Unorm`, `Rgba8Srgb`, `Bgra8Unorm`, `Bgra8Srgb`,
  `Rgba32Float`, `Depth32Float`, `R8Unorm`, `Rg8Unorm`, `Rgba16Float`,
  `R32Float`, `R32Uint`, `Depth24UnormStencil8`, and `Depth32FloatStencil8`.
  Images are 2D, device-local, optimal tiling, with positive width/height and a
  valid mip count.
- `Image.upload(data, size)` and `Image.readback(out, size)` cover the base mip
  only and require the exact base-level byte size
  (`width * height * gfx.image_format_bytes_per_pixel(format)`; depth readback
  is exposed through `RenderTarget.read_depth`). Upload leaves the image in a
  shader-read layout; readback stages to a host buffer and restores that
  layout.
- `image_desc(...)` uses the default image usage (transfer source/destination,
  sampled, plus color attachment for color formats or depth/stencil attachment
  for depth formats). `image_desc_with_usage(width, height, mip_levels, format,
  usage)` replaces it with an explicit combination of `GFX_IMAGE_USAGE_*` bits;
  request transfer bits yourself when uploading or reading back such an image.
  Unknown bits or class mismatches (for example `GFX_IMAGE_USAGE_STORAGE` or a
  color attachment on `Depth32Float`, or a depth/stencil attachment on a color
  format) fail with `InvalidArgument`; usage the format does not support on the
  device fails with `Unsupported`.
- `device.format_support(format)` returns a `FormatSupport` describing the
  device's features and limits for that format before you allocate anything.
  `is_depth` and `has_stencil` identify the format class; combined
  depth/stencil support varies by device, so gate `depth_stencil_attachment`,
  `transfer_src`, and `transfer_dst` usage on the discovered flags.
  `image.usage()` reports the requested bits for a live image.
- `image_format_is_depth(format)` and `image_format_has_stencil(format)` are
  root helpers that classify formats without a device.
- `ImageView` is created for the full 2D mip chain. Use it as a color
  attachment, depth attachment, or sampled image where the format is allowed.
  `image.create_view()` selects the format's full aspect (`Color`, `Depth`, or
  `DepthStencil` for combined formats); `image.create_aspect_view(aspect)`
  selects `Depth`, `Stencil`, or `DepthStencil` on combined images. A mismatched
  aspect returns an invalid view with `InvalidArgument`. For combined formats,
  `upload`/`readback` transfer the depth aspect only (4 bytes per pixel), and
  render-pass depth attachments must use the full-aspect view (`DepthStencil`
  for combined formats, `Depth` for `Depth32Float`).
- `Image.generate_mipmaps()` fills upper levels for 8-bit RGBA8/BGRA8 UNORM/sRGB
  images using linear blits (`vkCmdBlitImage`). Other formats report
  `Unsupported`. There is no public API to read a non-base mip level; tests
  verify generated levels with the `explicit_lod.frag.spv` probe shader and a
  render-target readback.

### Samplers and combined textures

```nirqoba
let gfx.SamplerDesc sampler_desc = gfx.sampler_desc(
    gfx.Filter.Nearest, gfx.Filter.Nearest,
    gfx.AddressMode.ClampToEdge, gfx.AddressMode.ClampToEdge,
    gfx.AddressMode.ClampToEdge, false, 1.0 as float
);
var gfx.Texture texture = device.create_texture(
    gfx.image_desc(8 as int32, 8 as int32, 1 as int32, gfx.ImageFormat.Rgba8Unorm),
    texels, 256 as uint64, sampler_desc
);
let gfx.GraphicsError bound = texture.bind(&bind_group, 0 as uint32);
```

- Filters are `Nearest` and `Linear` (min and mag). Address modes are `Repeat`,
  `MirroredRepeat`, `ClampToEdge`, and `ClampToBorder` for U, V, and W.
- Sampler creation rejects `anisotropy_enable = true` with `Unsupported`; the
  feature is not enabled by this release. `default_sampler_desc()` is
  linear/linear, repeat, anisotropy off.
- A `Texture` bundles an image, its view, and a sampler. `create_texture`
  copies `pixels` during creation (`byte_count` must equal the expected base
  size); `Texture.upload` replaces the base level; `Texture.bind(&group,
  binding)` updates a combined image sampler binding. Keep the `Texture` alive
  while the bind group references its image view and sampler.
- `SampledImage` and `Sampler` separate bindings are supported through
  `update_image` and `update_sampler`.

### Render targets

```nirqoba
var gfx.RenderTarget target = device.create_render_target(
    gfx.render_target_desc(
        64 as int32, 64 as int32, gfx.ImageFormat.Rgba8Unorm, true
    )
);
```

- A render target owns a sampleable color attachment and optionally a
  depth-class attachment (`Depth32Float`, `Depth24UnormStencil8`, or
  `Depth32FloatStencil8` chosen via `RenderTargetDesc.depth_format`).
  `upload_color` writes the base color level with the exact byte count;
  `read_color` returns those bytes after GPU work is complete; `read_depth`
  returns 4 bytes per pixel and requires a depth attachment (for combined
  formats it copies the depth aspect only; the stencil aspect is not read
  back). `render_target_desc` starts with `Depth32Float`; set `depth_format`
  before creation to use a combined format.
- `create_render_target_with_sampler(desc, sampler)` chooses the sampler used
  when sampling the color attachment; `create_render_target` uses the default
  sampler. `bind_color_texture(&group, binding)` binds the color view and that
  sampler as a combined image sampler, enabling readback-free compositing into
  another target.
- For a color-only target, create it with `with_depth = false` and set
  `rp.use_depth = false` on every pass into it; use pipelines with
  `depth_test = false` for those passes.
- Initialization validates the description before allocating. Failures roll
  back acquired objects in reverse order; cumulative `allocation_count` still
  records a color attachment that was genuinely allocated before rollback.

CPU conversion: `texture_convert_pixels(src_format, dst_format, src, dst,
width, height)` (or `texture.convert_pixels`) reorders 8-bit RGBA8/BGRA8
channels between UNORM and sRGB formats without sRGB decoding/encoding. It
does not accept `Rgba32Float` or depth formats and requires non-overlapping
buffers. See `tests/texture_utilities.nrqba` for every supported pair and error
case.

## Rendering to an offscreen target

This is the standard recording sequence used by `tests/scene_render.nrqba` and
`tests/fixtures_graphics.nrqba`:

```nirqoba
var gfx.CommandEncoder enc = device.create_command_encoder();
var gfx.RenderPassDesc rp = gfx.default_render_pass_desc();
rp.use_depth = false; // color-only target; keep true for a depth-tested target
rp.clear_r = 0.05 as float;
rp.clear_g = 0.06 as float;
rp.clear_b = 0.09 as float;
rp.clear_a = 1.0 as float;

let gfx.GraphicsError p1 = enc.begin_render_target_pass(&target, rp);
let gfx.GraphicsError p2 = enc.bind_group(0 as uint32, &group);
let gfx.GraphicsError p3 = enc.bind_pipeline(&pipeline);
let gfx.GraphicsError p4 = enc.bind_vertex_buffer(
    0 as uint32, &vertex_buffer, 0 as uint64
);
let gfx.GraphicsError p5 = enc.bind_index_buffer(
    &index_buffer, 0 as uint64, gfx.IndexType.Uint16
);
let gfx.GraphicsError p6 = enc.push_constants(
    0 as uint32, 80 as uint32, pc_bytes
);
let gfx.GraphicsError p7 = enc.draw_indexed(
    6 as uint32, 1 as uint32, 0 as uint32, 0 as int32, 0 as uint32
);
let gfx.GraphicsError p8 = enc.end_render_pass();
let gfx.GraphicsError p9 = enc.end();
let gfx.GraphicsError p10 = enc.submit_and_wait();
enc.destroy();

let gfx.GraphicsError rd = target.read_color(pixels, 16384 as uint64);
```

Check each returned `GraphicsError` in real code (`gfx.graphics_failed(err)`),
and stop recording on the first failure. Key points:

1. `begin_render_target_pass(&target, rp)` selects the target's color
   attachment and, when `rp.use_depth` is true, its depth attachment. With
   `rp.use_depth = true` on a color-only target the call fails with
   `InvalidArgument`; with `false` on a target that has depth, only the color
   attachment is used.
2. Bind the descriptor group and the pipeline in either order before drawing;
   both must be bound before the first draw. `bind_pipeline` requires
   `pipeline.uses_depth() == rp.use_depth` and a matching color format.
3. Bind vertex buffer(s) starting at binding 0 and an index buffer if using
   `draw_indexed`. Offsets must be aligned and in range. The built-in
   `Mesh.bind`/`Mesh.draw` helpers do this for you.
4. Push constants must fit the pipeline layout's range. `draw(vertex_count,
   instance_count, first_vertex, first_instance)` draws non-indexed geometry;
   `draw_indexed(index_count, instance_count, first_index, vertex_offset,
   first_instance)` draws indexed geometry.
5. End the pass before starting another or ending the encoder. An encoder
   holds at most 8 render passes.
6. `end()` finalizes recording. `submit_and_wait()` submits and waits for
   completion, after which CPU readbacks (`target.read_color`,
   `target.read_depth`, `buffer.download`) reflect the GPU work. `submit()`
   followed later by `wait()` is the asynchronous form.
7. `target.read_color` requires the exact byte count (width x height x 4 for
   8-bit formats); `target.read_depth` requires width x height x 4 for
   `Depth32Float` and the combined formats (the depth aspect is copied; stencil
   is not read back). Depth compare is less-or-equal, so clearing depth to 1.0
   lets a full-screen triangle at depth 1.0 pass when depth writes are enabled.
   The bound depth-tested pipeline's `depth_format` must match the target's
   depth attachment format.

For direct image-view textures the encoder also offers
`begin_render_pass(&color_view, rp)` and
`begin_render_pass_with_depth(&color_view, &depth_view, rp)`. These validate
that the attachments use the expected formats and depth usage; the depth view
must cover the format's full aspect (`Depth` for `Depth32Float`, `DepthStencil`
for combined formats).

Validation behavior: a failed recorded call also puts the encoder in an error
state; later recording calls report `InvalidState` until you destroy the
encoder. Do not continue recording after a failed call.

## Windowed rendering and the swapchain

The complete working flow is in `examples/2d_sprites/src/main.nrqba` and
`examples/rotating_cube/src/main.nrqba`. In outline:

1. Create a window with the SDK `win32.NativeWindow` and poll it with
   `window.poll_events()`.
2. Create `gfx.Instance` via `Instance.create()`, request an adapter
   (`request_adapter()`), request a device (`request_device()`), then create a
   surface with `instance.create_surface(window.handle())`. The handle crosses
   the API as `ptr void`.
3. Create a swapchain with
   `device.create_swapchain(&surface, gfx.default_swapchain_desc(width, height))`.
   Use `swap.format()` as the pipeline color format.
4. Each frame:
   - `var gfx.Frame frame = swap.acquire_frame();`
   - If `!frame.is_valid()` and `frame.last_error().kind` is
     `SwapchainOutOfDate` (or `swap.is_minimized()`), recreate the swapchain
     and retry.
   - Create an encoder, set up `RenderPassDesc` (with `use_depth = true` and a
     depth image view for 3D; `use_depth = false` for 2D), and call
     `begin_render_pass_frame_with_depth(&frame, &depth_view, rp)` or
     `begin_render_pass_frame(&frame, rp)`.
   - Bind, push, draw, `end_render_pass()`, `end()`, `submit()`, then
     `frame.present()`, then `wait()` (or wait before presenting if your
     frame-in-flight scheme requires it; the examples submit, present, then
     wait for the frame).
   - If `present()` reports `SwapchainOutOfDate`, wait for the encoder and
     recreate the swapchain.
   - Call `enc.destroy()` after the wait and `frame.destroy()` when done with
     the frame.
5. On resize or minimize, call `swap.recreate(width, height)`. Internally it
   waits for device idle and rebuilds the swapchain. An extent of 0 (minimized
   window) yields a non-valid minimized swapchain (`image_count() == 0`,
   `width() == height() == 0`), and `acquire_frame()` reports
   `SwapchainOutOfDate`; poll/recreate until the window is restored. The
   example's 3D path rebuilds its depth view and image whenever the swapchain
   extent changes.
6. A frame or encoder that was live across `recreate` becomes stale:
   `frame.present()` and `enc.submit()` report `InvalidState`. Destroy stale
   handles rather than reusing them.

Limits: FIFO presentation only; `Immediate` and `Mailbox` are `Unsupported`.
Swapchain images are color attachments only and cannot be read back through
the public API. The swapchain image count is driver-chosen (3 on the validated
adapter). Surface extent prefers the surface's current extent (Win32 client
area), so frame extents follow the client area rather than the requested size.
There is no multi-target, MSAA, or per-frame dynamic-rendering frame pass.

## Compute and synchronization

`tests/compute_dispatch.nrqba` and `tests/fixtures_graphics.nrqba` run this
workflow on hardware:

```nirqoba
// Layout: set 0 binding 0 storage buffer (compute), 4-byte push range.
var gfx.BindGroupLayoutDesc bgl_desc = gfx.empty_bind_group_layout_desc();
gfx.bind_group_layout_add_binding(
    &bgl_desc, 0 as uint32,
    gfx.DescriptorKind.StorageBuffer, gfx.ShaderStage.Compute
);
var gfx.BindGroupLayout bgl = device.create_bind_group_layout(bgl_desc);
var gfx.PipelineLayout pl = device.create_pipeline_layout_1(
    &bgl, 4 as uint32
);
var gfx.Shader sh_fill = device.create_shader("tests/shaders/compute_fill.spv");
var gfx.Shader sh_double = device.create_shader("tests/shaders/compute_double.spv");
var gfx.Pipeline p_fill = device.create_compute_pipeline(&sh_fill, &pl);
var gfx.Pipeline p_double = device.create_compute_pipeline(&sh_double, &pl);

var gfx.Buffer storage = gfx.create_storage_buffer(&device, 64 as uint64);
var gfx.BindGroup group = device.create_bind_group(&pl, 0 as uint32);
let gfx.GraphicsError b = group.update_buffer(
    0 as uint32, &storage, 0 as uint64, 0 as uint64
);

var gfx.CommandEncoder enc = device.create_command_encoder();
// ... bind p_fill, bind group, push the addend, then:
let gfx.GraphicsError d1 = enc.dispatch(4 as uint32, 1 as uint32, 1 as uint32);
let gfx.GraphicsError bar = enc.compute_barrier();
// ... bind p_double, then:
let gfx.GraphicsError d2 = enc.dispatch(4 as uint32, 1 as uint32, 1 as uint32);
let gfx.GraphicsError gbar = enc.compute_to_graphics_barrier();
let gfx.GraphicsError pe = enc.end();
let gfx.GraphicsError se = enc.submit_and_wait();
enc.destroy();

var ptr uint8 raw = memory.allocate<uint8>(64);
let gfx.GraphicsError dl = storage.download(raw, 64 as uint64);
```

Rules verified by the tests:

- Dispatch requires a compute pipeline bound on a recording encoder outside a
  render pass, a bound compute-compatible bind group, and nonzero group counts
  in X, Y, and Z; zero counts report `InvalidArgument`. Push constants for
  compute use the same alignment/fit checks as graphics.
- A graphics pipeline and a compute pipeline cannot be mixed for the other
  operation; `draw` with a compute pipeline or `dispatch` with a graphics
  pipeline reports `InvalidState`/`InvalidArgument`.
- `compute_barrier()` provides a storage-buffer memory barrier between compute
  writes and later compute reads/writes in the same encoder.
  `compute_to_graphics_barrier()` provides the barrier for compute writes read
  by later graphics work in the same encoder.
- After `submit_and_wait()`, download the storage buffer and verify results.
  The fill/double fixture computes `(index + addend) * 2` exactly; tests check
  every 32-bit float value. For a compute shader that feeds a fragment shader
  through a storage buffer, the fragment bind group layout declares
  `StorageBuffer` with stage `Fragment` (see `storage.frag.spv` and
  `tests/compute_dispatch.nrqba`).
- Compute submodule wrappers (`gcompute.dispatch`, `compute_barrier`,
  `compute_to_graphics_barrier`, `readback_storage_buffer`) forward to the
  same encoder/buffer operations.

Not implemented: indirect dispatch, storage images, per-buffer barriers,
dedicated compute queue selection, and layer-verified barrier masks. Vulkan
validation layers were not installed on the validation machine, so barrier
correctness is established by result-verified readbacks and invalid-command
tests, not by validation layers.

## Render graph planner

`RenderGraph` is a CPU-only planner. A typical session:

```nirqoba
var gfx.RenderGraph graph = gfx.RenderGraph.create();
let int32 scene = graph.add_color_resource(640 as int32, 360 as int32, gfx.ImageFormat.Rgba8Unorm);
let int32 depth = graph.add_depth_resource(640 as int32, 360 as int32);

var gfx.GraphPassDesc geometry = gfx.graph_pass_desc();
gfx.graph_pass_desc_set_color(&geometry, scene);
gfx.graph_pass_desc_set_depth(&geometry, depth);
let int32 geometry_pass = graph.add_pass(geometry);

// A composite pass reads `scene` and writes another color resource (omitted).
let gfx.GraphicsError compiled = graph.compile();
// Inspect graph.execution_order(0), graph.pass_dependency_count(pass),
// graph.pass_dependency(pass, i), graph.transition_count(),
// graph.transition(i); then destroy the graph.
```

- `add_color_resource`, `add_depth_resource`, and `add_texture_resource` return
  the new index or `-1` on error. Color and texture resources need non-depth
  formats; depth resources require a depth-class format (`Depth32Float`,
  `Depth24UnormStencil8`, or `Depth32FloatStencil8`); extents must be positive.
- Passes declare one color attachment, one depth attachment (or `-1`), up to 8
  reads, and up to 8 explicit `depends_on` pass indices. `add_pass` validates
  indices, kinds, formats, and that dependencies point to existing passes (and
  can be resolved deterministically; cycles are rejected).
- `compile()` computes a deterministic execution order. Dependencies include
  write-after-write, write-after-read, and read-after-write hazards, plus
  explicit dependencies. Read-before-write hazards and cycles fail. The
  transition plan uses `Undefined` as the initial layout, attachment layouts
  while rendering, and `ShaderRead` for sampled reads.
- Limits: 32 resources, 32 passes, 8 reads/dependencies per pass, 320
  transitions, 1024 edges. A graph may be compiled again after more
  declarations (if no error occurred) per the test coverage.

The graph never allocates images, aliases memory, records commands, or inserts
barriers. Use its order and transition plan to record passes yourself with
`CommandEncoder`. `tests/render_graph.nrqba` is a CPU-only test and is the
reference for every validation error and ordering rule.

## Meshes, materials, and high-level scene drawing

```nirqoba
// Mesh: copies vertex (and index) data immediately.
var gfx.Mesh mesh = gfx.create_quad_mesh(&device);
// Inside an active pass with a compatible pipeline bound:
var math3d.Mat4 model = math3d.mat4_identity(); // import math3d;
let gfx.GraphicsError dm = gfx.draw_scene_mesh(
    &enc, &pipeline, &mesh, &material, camera, model
);
```

- `Mesh.create(device, vertex_data, vertex_count, vertex_stride, topology)`
  and `Mesh.create_indexed(device, vertex_data, vertex_count, vertex_stride,
  index_data, index_count, index_type, topology)` upload into library-owned
  buffers and copy the caller's data; the caller may release it immediately.
- `mesh.bind(&enc)` binds the vertex buffer at binding 0 and the index buffer
  (if indexed). `mesh.draw(&enc)` binds both itself and draws one instance;
  `mesh.draw_instanced(&enc, instance_count)` draws the given instance count.
  These calls require an active pass and bound compatible pipeline.
- `Material.create(&device, params)` creates a material with a 1x1 white
  albedo and default sampler. `Material.create_textured(&device, params,
  pixels, byte_count, width, height, sampler)` copies RGBA8 pixels
  (`byte_count == width * height * 4`). A material owns set 0: binding 0 is
  the albedo combined image sampler and binding 1 is the material parameter
  uniform buffer (fragment-visible, no push constants).
- `material.set_params(params)` rewrites the uniform buffer;
  `material.set_albedo(pixels, byte_count)` replaces the albedo base level.
  `material.bind(&enc)` binds set 0. `material.create_pipeline(&device, &vs,
  &fs, desc)` creates a graphics pipeline using the material's layout; ensure
  `desc.color_format` and `desc.depth_test` match the pass you will draw in.
- `draw_scene_mesh(&enc, &pipeline, &mesh, &material, camera, model)` binds the
  material set 0, binds the pipeline, binds the mesh buffers at binding 0,
  pushes the 128-byte scene block (`mvp` from `camera` and `model`, then
  `model`), and draws one instance. Use `mesh.vert.spv` and either
  `material.frag.spv` (with the material layout) or `mesh.frag.spv` (with a
  texture layout and 128-byte push range). All failures are recorded on the
  encoder too.
- Built-in material lighting is the single light described in the shader
  table; metallic and roughness are stored in the uniform buffer for custom
  shaders and are not evaluated by `material.frag.spv`. Each material owns its
  layout and texture, so there is no material batching path.

Examples: `tests/mesh_material.nrqba` (mesh and material API) and
`tests/scene_render.nrqba` (camera, mesh, material, sprite overlay, offscreen
target with depth, readback).

## Post-processing

```nirqoba
var gfx.PostProcess pproc = device.create_post_process(
    &fs_texture, &pl_tex, gfx.ImageFormat.Rgba8Unorm
);
var gfx.BindGroup pp_group = device.create_bind_group(&pl_tex, 0 as uint32);
// Bind a combined image sampler (for example a RenderTarget's color texture).
let gfx.GraphicsError ub = pp_group.update_image_sampler(
    0 as uint32, &view, &sampler
);

var gfx.CommandEncoder enc = device.create_command_encoder();
let gfx.GraphicsError applied = pproc.apply(&enc, &pp_target, &pp_group);
let gfx.GraphicsError ee = enc.end();
let gfx.GraphicsError sw = enc.submit_and_wait();
enc.destroy();
```

- `create_post_process(fs, layout, color_format)` creates a full-screen
  triangle pipeline with the caller's fragment shader and one pipeline layout
  with set 0. The fragment shader must be a fragment-stage shader, the layout
  must have at least one set, and `color_format` must be a non-depth format.
- `apply(&enc, &target, &group)` records a full-screen triangle pass into
  `target` without clearing it. The target must be color-only (`has_depth() ==
  false`) with `color_format()` equal to `pproc.color_format()`, the group must
  be a complete set-0 group compatible with the pipeline layout, and the
  encoder must be recording outside a pass. Wrong target depth/format or group
  compatibility reports `InvalidArgument`; an incomplete group or wrong encoder
  state reports `InvalidState`.
- Each successful `apply` consumes one of the encoder's 8 render passes and is
  reflected in `stats()` as one render pass, one draw, one pipeline binding,
  and one descriptor binding. The target's existing color contents are loaded,
  not cleared.
- There is no built-in effect chain, ping-pong helper, or blending. Chain
  passes by calling `apply` again with a different target and bind group.
  `tests/texture_utilities.nrqba` covers creation errors, apply errors, and the
  verified composite result.

## Render statistics and GPU timers

`CommandEncoder.stats()` describes what the encoder has successfully recorded:
passes, draw calls (indexed and non-indexed), dispatches, barriers, push
constant calls, pipeline bindings, descriptor bindings, and vertex/index buffer
bindings. Bindings are counted when they become active native bindings, not
when a group is merely queued before a pipeline. `RenderStats` is not a GPU
performance counter.

GPU timing uses timestamp queries:

```nirqoba
var gfx.GpuTimer timer = device.create_gpu_timer();
var gfx.CommandEncoder enc = device.create_command_encoder();
let gfx.GraphicsError ts = enc.start_timer(&timer);
// ... record a render pass or dispatch ...
let gfx.GraphicsError te = enc.end_timer(&timer);
let gfx.GraphicsError en = enc.end();
let gfx.GraphicsError sw = enc.submit_and_wait();
let gfx.GpuTiming timing = timer.read();
```

- `start_timer`/`end_timer` are recorded outside render passes on a recording
  encoder. Only one timer pair may be open on an encoder at a time; ending
  without starting, ending a different timer, or recording on a completed
  encoder reports `InvalidState`. A timer handle cannot be reused until its
  previous pair is closed.
- `timer.read()` is non-blocking. It returns `available = false` before a pair
  is submitted and while the pair is pending, and `available = true` with
  tick counts and `elapsed_ms` once the submission has completed. A destroyed
  timer reports `available = false` and `InvalidState` on `last_error()`.
- Timers require device timestamp support; otherwise timer creation is invalid
  with `Unsupported`. The test backend rejects GPU timers with `Unsupported`.
- `tests/texture_utilities.nrqba` covers the error matrix, pending/done reads,
  two timers on separate encoders, and destroyed-timer behavior.

## Resource lifetime, deferred cleanup, and statistics

- Declare owning handles in dependency order so automatic `Drop` runs in
  reverse order: instance, adapter, device, surface, swapchain, then resources
  and pipelines that depend on the device. Destroy swapchains before surfaces,
  surfaces and resources before the device, and adapters/instances last.
  `Queue` is a non-owning view; destroying it only invalidates the view.
- Explicit `destroy()` is idempotent. A handle used after destroy fails with
  `InvalidState`. A failed-construction handle reports its creation error and
  also rejects operations.
- GPU work can outlive lexical scope. Destroying a resource with pending
  transfer work invalidates its handle immediately and parks native objects in
  the deferred table (64 resources, 16 pending transfers; the device flushes
  when full). `process_deferred()` reaps completed work without waiting;
  `flush_deferred()` waits and reaps. `Device.destroy()` waits for pending work
  and releases everything before destroying the device.
- `Device.resource_stats()` returns:
  - `live_buffers`, `live_images`, `live_image_views`, `live_samplers` - live
    handles of each kind.
  - `allocation_count`, `total_allocated_bytes` - cumulative buffer and image
    allocation counts/bytes since device creation; never decremented.
  - `allocated_bytes` - bytes of live allocated buffers/images; drops
    immediately on destroy when no transfer is pending.
  - `deferred_bytes` - bytes whose native objects await verified completion.
  Views, samplers, pipeline caches, pipelines, layouts, bind groups, and query
  pools are not included in the allocation counters; internal staging
  allocations are excluded too. Staging and transfer submissions are still
  tracked so nothing is freed before completion.
- After tearing everything down, all `live_*`, `allocated_bytes`, and
  `deferred_bytes` should be zero while `allocation_count` and
  `total_allocated_bytes` retain their cumulative values. The stress tests
  assert this after every round.

## Nirqoba language notes for library users

These come from the compiler version used for validation and are not graphics
API rules, but they affect how snippets are written:

- Unsuffixed floating-point literals are doubles. Write every float literal
  with ` as float`, for example `0.5 as float`, and `1 as int32` / `0 as
  uint32` when an exact-width integer is required.
- A local variable passed by address to a `borrow ptr`/`borrow mut ptr`
  parameter must be declared `var`, not `let`. `var` handles are also required
  for `&handle` arguments.
- `memory.allocate<T>(size)` takes bytes, not element count. For example, 16
  floats need `memory.allocate<float>(64)` and 20 floats (an 80-byte push block)
  need `memory.allocate<float>(80)`. Local allocations are released
  automatically at scope exit; do not pass an undersized block to a library
  write, because overflow can corrupt the heap and appear as a crash at process
  exit.
- A pointer cannot be cast to an unsigned integer; use the pointer types the
  API expects (`ptr uint8` for byte buffers, `ptr float` for float arrays, with
  `as ptr uint8` casts between them).
- `borrow ptr` parameters cannot be cast with `as ptr` or have their address
  taken. When a helper needs mutable access to an array, declare that
  parameter `borrow mut ptr` and pass the caller's `var ptr` local directly.
- `string`/`string_owned` expose `.length`. `print` accepts `bool` and
  `string`.
- Compiler limitation: inside a very large function, repeated direct calls on
  the same receiver (for example `device.resource_stats()` after mutations) can
  return stale pre-mutation values. Small helper functions taking `borrow ptr`
  handles return fresh values; the stress tests use that pattern. This is a
  compiler issue recorded in `docs/validation.md`, not library behavior.
