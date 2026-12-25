# Public API Reference

This is the reference for the public API of Nirqoba Graphics `0.1.0`. The
authoritative declarations live in `lib/nirqoba_graphics/graphics.nrqba` and the
public submodules; this document describes that surface and the behavior
verified by the test suite. Private modules (`nirqoba_graphics.internal` and
`lib/nirqoba_graphics/internal/*`) are not part of the public contract.

## Importing and ownership

```nirqoba
import nirqoba_graphics as gfx;              // root: every public declaration
import nirqoba_graphics.compute as gcompute; // selective submodule facade
import nirqoba_graphics.vulkan as vk;        // explicit Vulkan backend facade
```

- The root is backend-independent. Only `nirqoba_graphics.vulkan` is a
  backend-specific public module, and it exposes only backend identity,
  availability, and instance creation.
- Submodules alias types and wrap selected helpers; they do not re-export
  static methods or enum variants. Use the root alias for
  `gfx.Instance.create()`, `gfx.Mesh.create(...)`, `gfx.Material.create(...)`,
  `gfx.RenderGraph.create()`, and for all enum variants.
- There is no package-level `init()`. Importing a module has no side effects.
- Public classes are owning handles. Passing a handle to another object does
  not transfer ownership. `destroy()` releases the object once; a second call
  is a safe no-op, and `Drop` calls `destroy()`. Destroy dependents before
  their parent; `Device.destroy()` waits for the device to become idle first.
- A failed creation returns an invalid handle (`is_valid()` is false) and
  records the reason in `last_error()`. Operations that can fail return
  `GraphicsError`; getters return defaults on null state. Handles record their
  last error, and a successful mutation resets it to `None`.
- Borrowed API parameters are passed as `borrow ptr` / `borrow mut ptr`. In
  Nirqoba, a local passed by address must be declared `var`, not `let`.
- A destroyed or failed handle rejects operations with `InvalidState`, except
  that a failed descriptor reports its descriptor-specific kind (such as
  `InvalidArgument` or `Unsupported`).

## Version

| Declaration | Value in `0.1.0` |
| --- | --- |
| `GFX_VERSION_MAJOR` | `0` |
| `GFX_VERSION_MINOR` | `1` |
| `GFX_VERSION_PATCH` | `0` |
| `GFX_VERSION_STRING` | `"0.1.0"` |
| `version()` | `"0.1.0"` |
| `version_major()` / `version_minor()` / `version_patch()` | `0` / `1` / `0` |

The graphics package version is independent of the Nirqoba compiler version.

## Core types

### Backends, devices, and errors

```nirqoba
public enum BackendKind { Auto, Vulkan, Null, Test }
public enum QueueKind { Graphics, Compute, Transfer }

public enum ErrorKind {
    None, BackendUnavailable, ExtensionUnavailable, AdapterUnavailable,
    DeviceCreationFailed, OutOfMemory, InvalidArgument, InvalidState,
    Unsupported, Timeout, DeviceLost, ShaderLoadFailed,
    PipelineCreationFailed, SurfaceCreationFailed, SwapchainOutOfDate,
    ResourceBusy, Unknown
}

public struct GraphicsError { public ErrorKind kind; public int32 code; }

public struct BackendInfo {
    public BackendKind kind;
    public string name;
    public bool compiled_in;
    public int32 priority;
}

public struct DeviceCapabilities {
    public int32 api_major;
    public int32 api_minor;
    public int32 max_push_constant_size;
    public int32 max_image_dimension_2d;
    public int32 max_color_attachments;
    public bool supports_compute;
    public bool supports_sampled_images;
    public bool supports_depth;
    public bool supports_swapchain;
    public bool supports_timeline_semaphores;
    public bool supports_timestamps;
    public float timestamp_period_ns;
}

public struct AdapterInfo {
    public string_owned name;
    public uint32 vendor_id;
    public uint32 device_id;
    public int32 device_type;
    public uint32 api_version;
    public uint32 driver_version;
    public uint32 memory_heap_count;
    public uint64 memory_size;
    public bool has_graphics;
    public bool has_compute;
    public bool has_transfer;
}

public struct DeviceInfo {
    public string_owned adapter_name;
    public uint32 vendor_id;
    public uint32 device_id;
    public int32 device_type;
    public int32 api_major;
    public int32 api_minor;
    public uint32 driver_version;
    public DeviceCapabilities capabilities;
}
```

`GraphicsError.code` carries the backend-specific code (for example a Vulkan
result or a descriptive nonzero code for shader loading). Test against `kind`,
not `code`. `error_kind_name(kind)` returns the lowercase hyphenated name
(`"invalid-argument"`, `"swapchain-out-of-date"`, etc.) or `"unknown"`.

Backend metadata: `Auto` has priority 200, `Vulkan` 100, `Test` 10, `Null` 0.
`resolve_backend(BackendKind requested)` maps `Auto` to `Vulkan`; every backend
is reported as compiled in. Creating a `Null` instance loads no driver and
reports zero adapters. `Test` is a deterministic CPU-side validation backend
for tests: it never executes GPU work, rejects surfaces, swapchains, pipeline
cache serialization, GPU timers, and anisotropy with `Unsupported`, and is not
a rendering backend for applications.

### Math values

```nirqoba
public struct Quat { public float x; public float y; public float z; public float w; }

public struct Transform {
    public math3d.Vec3 position;
    public Quat rotation;
    public math3d.Vec3 scale;
}

public struct Camera {
    public math3d.Vec3 position;
    public math3d.Vec3 target;
    public math3d.Vec3 up;
    public float fov_y_radians;
    public float aspect;
    public float near_z;
    public float far_z;
    public bool orthographic;
    public float ortho_height;
}
```

`Camera` projections use Vulkan clip space (depth 0..1, Y down in clip space).

### Buffers, images, and samplers

```nirqoba
public enum BufferKind { Vertex, Index, Uniform, Storage, Staging, Readback }
public struct BufferDesc { public uint64 size; public BufferKind kind; public bool host_visible; }

public enum ImageFormat {
    Rgba8Unorm, Rgba8Srgb, Bgra8Unorm, Bgra8Srgb, Rgba32Float, Depth32Float,
    R8Unorm, Rg8Unorm, Rgba16Float, R32Float, R32Uint,
    Depth24UnormStencil8, Depth32FloatStencil8
}
// Selects the aspect a view exposes. Color formats allow only Color;
// Depth32Float allows only Depth; combined formats allow Depth, Stencil, or
// DepthStencil.
public enum ImageAspect { Color, Depth, Stencil, DepthStencil }
public struct ImageDesc {
    public int32 width;
    public int32 height;
    public int32 mip_levels;
    public ImageFormat format;
    public uint32 usage;
}

// Usage flags (combinable with `|`; values match Vulkan's usage flags):
public const uint32 GFX_IMAGE_USAGE_DEFAULT = 0;
public const uint32 GFX_IMAGE_USAGE_TRANSFER_SRC = 1;
public const uint32 GFX_IMAGE_USAGE_TRANSFER_DST = 2;
public const uint32 GFX_IMAGE_USAGE_SAMPLED = 4;
public const uint32 GFX_IMAGE_USAGE_STORAGE = 8;
public const uint32 GFX_IMAGE_USAGE_COLOR_ATTACHMENT = 16;
public const uint32 GFX_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT = 32;

public struct FormatSupport {
    public bool supported;
    public bool sampled;
    public bool storage;
    public bool color_attachment;
    public bool depth_stencil_attachment;
    public bool transfer_src;
    public bool transfer_dst;
    public bool linear_filter;
    public bool blit_src;
    public bool blit_dst;
    public int32 max_width;
    public int32 max_height;
    public int32 max_mip_levels;
    public bool is_depth;
    public bool has_stencil;
    public int32 bytes_per_pixel;
}

public enum Filter { Nearest, Linear }
public enum AddressMode { Repeat, MirroredRepeat, ClampToEdge, ClampToBorder }
public struct SamplerDesc {
    public Filter min_filter;
    public Filter mag_filter;
    public AddressMode address_u;
    public AddressMode address_v;
    public AddressMode address_w;
    public bool anisotropy_enable;
    public float max_anisotropy;
}

public struct RenderTargetDesc {
    public int32 width;
    public int32 height;
    public ImageFormat color_format;
    public bool has_depth;
    public ImageFormat depth_format;
}
```

Defaults and validation:

- `buffer_desc(size, kind, host_visible)`: size is in bytes. `Storage` buffers
  used for compute require a nonzero size that is a multiple of 4.
  `storage_buffer_desc(size)` is `Storage`, host-visible.
  `readback_buffer_desc(size)` is `Readback`, host-visible: a transfer
  destination in coherent host-visible memory intended to receive GPU readback
  copies. `Readback` buffers always request host-visible memory regardless of
  the `host_visible` field.
- `image_desc(width, height, mip_levels, format)`: width/height must be
  positive; mip levels 1..N where N is the full chain for the dimensions.
  `depth_image_desc(width, height)` is a single-mip `Depth32Float` image.
  Both set `usage = GFX_IMAGE_USAGE_DEFAULT`. `image_desc_with_usage(width,
  height, mip_levels, format, usage)` takes an explicit usage combination.
- `usage = GFX_IMAGE_USAGE_DEFAULT` (zero) selects transfer source and
  destination, sampled, and the attachment usage matching the format class
  (color attachment for color formats, depth/stencil attachment for depth
  formats). Explicit usage is validated without clamping: unknown bits or usage
  that contradicts the format class (color attachment or storage on a depth
  format; depth/stencil attachment on a color format) are `InvalidArgument`;
  usage the format does not support on the device (queried from the image
  format features) is `Unsupported`. Explicit usage replaces the default, so
  request transfer bits explicitly if uploads or readbacks are needed.
- `image_format_bytes_per_pixel(format)` returns the tightly packed bytes per
  pixel (1 `R8Unorm`, 2 `Rg8Unorm`, 4 for 8-bit RGBA/BGRA, single-channel
  32-bit formats, `Depth32Float`, and the combined depth/stencil formats,
  8 `Rgba16Float`, 16 `Rgba32Float`; 0 for unknown formats).
  `image_format_is_depth(format)` is true for `Depth32Float`,
  `Depth24UnormStencil8`, and `Depth32FloatStencil8`;
  `image_format_has_stencil(format)` is true for the two combined formats.
- `Device.format_support(format)` reports optimal-tiling format features
  (sampled, storage, color/depth attachment, transfer, blit, linear filter),
  `is_depth`, `has_stencil`, `bytes_per_pixel`, and the maximum width, height,
  and mip levels for the default usage combination. Unknown formats and invalid
  devices return `empty_format_support()` (all false, zero limits). On the test
  backend the table is deterministic: every known format is sampled, transfer
  source and destination, blit source and destination, and supports the
  attachment for its class; linear filtering is reported for all formats except
  `Depth32Float`, `R32Uint`, `Depth24UnormStencil8`, and
  `Depth32FloatStencil8`; storage is reported only for `Rgba32Float`,
  `Rgba16Float`, `R32Float`, and `R32Uint`; limits are 16384 x 16384 with 15
  mip levels. Real-device support for the combined formats is probed from the
  driver and may be absent; feature-gate creation with
  `depth_stencil_attachment`, `transfer_src`, and `transfer_dst`.
- `default_sampler_desc()` is linear/linear with repeat addressing on U/V/W,
  anisotropy disabled, max anisotropy 1.0. Any enabled anisotropy sampler is
  rejected with `Unsupported`.
- `default_render_target_desc()` has zero extent, `Rgba8Unorm` color,
  `has_depth = true`, and `Depth32Float` depth. `render_target_desc(w, h,
  format, with_depth)` fills the extent and selects a `Depth32Float` depth
  attachment only when `with_depth` is true; set `depth_format` on the returned
  description to use `Depth24UnormStencil8` or `Depth32FloatStencil8`.
- Color targets must use a non-depth format; `depth_format` must be one of the
  three depth-class formats (`Depth32Float`, `Depth24UnormStencil8`,
  `Depth32FloatStencil8`) and is validated even when `has_depth` is false.

### Shaders, vertices, and pipelines

```nirqoba
public enum ShaderStage { Vertex, Fragment, Compute }

public enum PrimitiveTopology { TriangleList, TriangleStrip, LineList, PointList }
public enum IndexType { Uint16, Uint32 }
public enum CullMode { None, Front, Back }
public enum FrontFace { Clockwise, CounterClockwise }
public enum VertexFormat { Float32, Float32x2, Float32x3, Float32x4, Uint32 }

public struct VertexBindingDesc {
    public uint32 binding;
    public uint32 stride;
    public bool instanced;
}
public struct VertexAttributeDesc {
    public uint32 location;
    public uint32 binding;
    public VertexFormat format;
    public uint32 offset;
}
public struct VertexLayoutDesc {
    public uint32 stride;
    public int32 attribute_count;
    public VertexAttributeDesc[8] attributes;
}

public struct PipelineDesc {
    public PrimitiveTopology topology;
    public CullMode cull_mode;
    public FrontFace front_face;
    public bool depth_test;
    public bool depth_write;
    public ImageFormat depth_format;
    public ImageFormat color_format;
    public int32 vertex_binding_count;
    public VertexBindingDesc[4] vertex_bindings;
    public int32 vertex_attribute_count;
    public VertexAttributeDesc[8] vertex_attributes;
}
```

`default_pipeline_desc()` is `TriangleList`, cull `None`, front face
`CounterClockwise`, depth test/write off, `Depth32Float` depth format,
`Rgba8Unorm` color, and no vertex bindings or attributes. When `depth_test` is
true, `depth_format` must be a depth-class format (otherwise
`InvalidArgument`); when `depth_test` is false it is ignored for rendering. `vertex_binding_desc(binding, stride, instanced)` and
`vertex_attribute_desc(location, binding, format, offset)` build entries.
`pipeline_desc_apply_vertex_layout(desc, layout)` adds binding 0 with the
layout stride and copies the layout's attributes.

Fixed capacities: at most 4 vertex bindings and 8 vertex attributes per
pipeline (and 8 attributes per `VertexLayoutDesc`). Add helpers silently ignore
entries past capacity. `vertex_format_size` returns 4, 8, 12, 16, or 4 bytes
for the listed formats. `vertex_layout_is_valid` requires a nonzero stride,
1..8 attributes, known formats that fit inside the stride, and unique
locations. Built-in layouts: `vertex_layout_position()` (loc 0 `Float32x3` @0,
stride 12), `vertex_layout_position_color()` (loc 0 `Float32x3` @0, loc 1
`Float32x3` @12, stride 24), `vertex_layout_position_uv()` (loc 0 `Float32x3`
@0, loc 1 `Float32x2` @12, stride 20), `vertex_layout_position_uv_normal()`
(loc 0 `Float32x3` @0, loc 1 `Float32x2` @12, loc 2 `Float32x3` @20, stride
32).

### Descriptor bindings and pipeline layouts

```nirqoba
public enum DescriptorKind {
    UniformBuffer, StorageBuffer, SampledImage, Sampler,
    CombinedImageSampler, StorageImage
}
public struct DescriptorBindingDesc {
    public uint32 binding;
    public DescriptorKind kind;
    public ShaderStage stage;
}
public struct BindGroupLayoutDesc {
    public int32 binding_count;
    public DescriptorBindingDesc[8] bindings;
}
```

`empty_bind_group_layout_desc()` starts with zero bindings;
`bind_group_layout_add_binding(desc, binding, kind, stage)` appends one
(non-null `desc`; ignored past 8 bindings). `StorageImage` descriptors are
rejected with `Unsupported`. Pipeline layouts hold at most 3 descriptor sets,
at indices 0, 1, and 2. Each set is created from the layout at that index.

### Render passes, swapchains, and statistics

```nirqoba
public struct RenderPassDesc {
    public float clear_r;
    public float clear_g;
    public float clear_b;
    public float clear_a;
    public float clear_depth_value;
    public bool clear_color;
    public bool clear_depth_enabled;
    public bool use_depth;
}

public enum PresentMode { Fifo, Immediate, Mailbox }
public struct SwapchainDesc {
    public int32 width;
    public int32 height;
    public PresentMode present_mode;
    public int32 frames_in_flight;
}

public struct ResourceStats {
    public int64 live_buffers;
    public int64 live_images;
    public int64 live_image_views;
    public int64 live_samplers;
    public int64 allocation_count;
    public uint64 allocated_bytes;
    public uint64 deferred_bytes;
    public uint64 total_allocated_bytes;
}

public struct MemoryPolicy {
    public uint64 block_bytes;
    public uint64 max_block_bytes;
    public uint64 dedicated_threshold;
    public bool allow_growth;
    public bool keep_empty_blocks;
    public bool use_heap_budget;
    public uint64 budget_bytes;
    public int32 max_empty_blocks;
}

public struct MemoryStats {
    public uint64 committed_bytes;
    public uint64 live_bytes;
    public uint64 live_reserved_bytes;
    public uint64 peak_live_bytes;
    public uint64 peak_reserved_bytes;
    public uint64 peak_committed_bytes;
    public uint64 cumulative_block_bytes;
    public uint64 free_bytes;
    public uint64 largest_free_block;
    public uint32 fragmentation_permille;
    public int32 block_count;
    public int32 dedicated_block_count;
    public int64 live_allocations;
    public int64 pooled_allocations_live;
    public int64 dedicated_allocations_live;
    public int64 total_allocations;
    public int64 total_frees;
    public int64 total_blocks_created;
    public int64 total_blocks_destroyed;
    public int64 total_pooled_allocations;
    public int64 total_dedicated_allocations;
    public int64 reuse_hits;
    public int64 failed_allocations;
    public int64 budget_rejections;
    public uint64 budget_bytes;
    public uint64 heap_bytes;
}

public struct RenderStats {
    public int64 render_passes;
    public int64 draw_calls;
    public int64 indexed_draw_calls;
    public int64 dispatches;
    public int64 barriers;
    public int64 push_constant_calls;
    public int64 pipeline_bindings;
    public int64 descriptor_bindings;
    public int64 vertex_buffer_bindings;
    public int64 index_buffer_bindings;
}

public struct GpuTiming {
    public bool available;
    public uint64 start_ticks;
    public uint64 end_ticks;
    public float elapsed_ms;
}
```

`default_render_pass_desc()` clears color to (0, 0, 0, 1), clears depth to
1.0, and has `clear_color`, `clear_depth_enabled`, and `use_depth` all true.
Set `use_depth = false` for a pass into a color-only target or a frame pass
without a depth attachment. `default_swapchain_desc(width, height)` is FIFO
with 2 frames in flight; sizes must be positive where a swapchain is created.
`empty_resource_stats()`, `empty_render_stats()`, and `empty_gpu_timing()`
return zeroed values.

`ResourceStats` rules: `allocation_count` and `total_allocated_bytes` are
cumulative. `live_*` and `allocated_bytes` drop as soon as a resource is
destroyed when no transfer work is pending; resources with pending transfers
stay in `deferred_bytes` until verified completion. Views, samplers,
pipelines, layouts, caches, bind groups, and query pools do not increment the
buffer/image allocation counters. An invalid device reports empty stats.
`RenderStats` counts successfully recorded commands, not GPU execution.

`MemoryPolicy` configures the GPU memory pool allocator:
`GFX_MEMORY_DEFAULT_BLOCK_BYTES` (8 MiB), `GFX_MEMORY_DEFAULT_MAX_BLOCK_BYTES`
(64 MiB), and `GFX_MEMORY_DEFAULT_DEDICATED_THRESHOLD` (16 MiB) are the default
sizes, and `GFX_MEMORY_MIN_BLOCK_BYTES` (4096) is the smallest accepted block
size. `default_memory_policy()` returns the policy used by a new device:
`allow_growth`, `keep_empty_blocks`, and `use_heap_budget` enabled,
`budget_bytes = 0`, and `max_empty_blocks = 1`. Policy changes apply to blocks
created after the change; existing blocks keep their size.

`MemoryStats` reports allocator state. `committed_bytes` is driver memory held
by pool blocks; `live_bytes` and `live_reserved_bytes` are requested and
alignment-padded live allocation bytes; `peak_*` are maxima since device
creation; `cumulative_block_bytes` is every block byte ever allocated;
`free_bytes` and `largest_free_block` describe free space in pooled blocks;
`fragmentation_permille` is
`(free_bytes - largest_free_block) * 1000 / free_bytes`. `total_*` and
`reuse_hits` are monotonic counters. `budget_bytes` is the effective
committed-byte cap (explicit policy `budget_bytes` when nonzero, otherwise the
largest heap when `use_heap_budget` is enabled, otherwise zero) and
`heap_bytes` is the largest heap reported by the adapter. Internal staging
allocations are included in these statistics even though `ResourceStats`
excludes them. `empty_memory_stats()` returns zeroed values.

### Render graph

```nirqoba
public enum GraphResourceKind { Color, Depth, Texture }
public enum GraphImageLayout {
    Undefined, ColorAttachment, DepthAttachment, ShaderRead
}
public struct GraphResourceDesc {
    public GraphResourceKind kind;
    public int32 width;
    public int32 height;
    public ImageFormat format;
}
public struct GraphPassDesc {
    public int32 color_attachment;
    public int32 depth_attachment;
    public int32 read_count;
    public int32[8] reads;
    public int32 explicit_dep_count;
    public int32[8] depends_on;
}
public struct GraphTransition {
    public int32 resource;
    public int32 pass;
    public GraphImageLayout from;
    public GraphImageLayout to;
}
```

`graph_pass_desc()` uses `-1` for "no attachment" and starts with no reads or
explicit dependencies. `graph_resource_desc(kind, width, height, format)`
builds a resource description. Color resources require a non-depth format;
depth resources require a depth-class format; texture resources require a
non-depth format. Fixed limits: 32 resources, 32 passes, 8 reads and 8 explicit
dependencies per pass, 320 planned transitions, and 1024 dependency edges. The
render graph is a CPU-side planner only (see `RenderGraph`).

### Material parameters

```nirqoba
public struct MaterialParams {
    public math3d.Vec4 base_color;
    public float metallic;
    public float roughness;
    public float emissive;
}
```

`default_material_params()` is white (1, 1, 1, 1), metallic 0.0, roughness 0.5,
emissive 0.0. `material_params_write(params, out, offset)` writes eight floats
at `out[offset..offset+7]`: base color r, g, b, a, then roughness, metallic,
emissive, and 1.0. This matches the material uniform buffer (set 0 binding 1)
and `material.frag.spv`.

## Root helper functions

All root helpers are called through the root import, for example
`gfx.default_pipeline_desc()`.

| Area | Functions |
| --- | --- |
| Version | `version()`, `version_major()`, `version_minor()`, `version_patch()` |
| Errors | `graphics_ok()`, `graphics_error(kind, code)`, `graphics_failed(error)`, `error_kind_name(kind)` |
| Backends | `backend_info(kind)`, `resolve_backend(requested)`, `empty_capabilities()` |
| Math | `quat_identity()`, `quat_from_axis_angle(axis, radians)`, `quat_conjugate(q)`, `quat_normalize(q)`, `quat_mul(a, b)`, `quat_rotate_vec3(q, v)`, `quat_to_mat4(q)`, `transform_identity()`, `transform_from_position(position)`, `transform_from_rotation(rotation)`, `transform_from_trs(position, rotation, scale)`, `transform_to_matrix(t)`, `transform_point(t, point)`, `transform_direction(t, direction)`, `transform_mul(parent, child)`, `mat4_ortho_vk(left, right, bottom, top, near_z, far_z)`, `camera_perspective(fov_y_radians, aspect, near_z, far_z)`, `camera_perspective_look_at(eye, target, up, fov_y_radians, aspect, near_z, far_z)`, `camera_orthographic_look_at(eye, target, up, view_height, aspect, near_z, far_z)`, `camera_view(c)`, `camera_projection(c)`, `camera_view_projection(c)`, `camera_is_valid(c)` |
| Buffers | `buffer_desc(size, kind, host_visible)`, `storage_buffer_desc(size)`, `readback_buffer_desc(size)`, `create_storage_buffer(device, size)`, `create_readback_buffer(device, size)` |
| Images and samplers | `image_desc(width, height, mip_levels, format)`, `image_desc_with_usage(width, height, mip_levels, format, usage)`, `depth_image_desc(width, height)`, `image_format_bytes_per_pixel(format)`, `image_format_is_depth(format)`, `image_format_has_stencil(format)`, `empty_format_support()`, `sampler_desc(min_filter, mag_filter, address_u, address_v, address_w, anisotropy_enable, max_anisotropy)`, `default_sampler_desc()` (constants `GFX_IMAGE_USAGE_DEFAULT`, `GFX_IMAGE_USAGE_TRANSFER_SRC`, `GFX_IMAGE_USAGE_TRANSFER_DST`, `GFX_IMAGE_USAGE_SAMPLED`, `GFX_IMAGE_USAGE_STORAGE`, `GFX_IMAGE_USAGE_COLOR_ATTACHMENT`, `GFX_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT`) |
| Render targets | `default_render_target_desc()`, `render_target_desc(width, height, color_format, with_depth)` |
| Bind group layouts | `empty_bind_group_layout_desc()`, `bind_group_layout_add_binding(desc, binding, kind, stage)` |
| Pipeline descriptors | `vertex_binding_desc(binding, stride, instanced)`, `vertex_attribute_desc(location, binding, format, offset)`, `default_pipeline_desc()`, `pipeline_desc_add_vertex_binding(desc, binding)`, `pipeline_desc_add_vertex_attribute(desc, attribute)`, `pipeline_desc_apply_vertex_layout(desc, layout)` |
| Render passes | `default_render_pass_desc()` |
| Statistics and timing | `empty_resource_stats()`, `empty_render_stats()`, `empty_gpu_timing()` |
| Memory pools | `default_memory_policy()`, `empty_memory_stats()` (constants `GFX_MEMORY_DEFAULT_BLOCK_BYTES`, `GFX_MEMORY_DEFAULT_MAX_BLOCK_BYTES`, `GFX_MEMORY_DEFAULT_DEDICATED_THRESHOLD`, `GFX_MEMORY_MIN_BLOCK_BYTES`) |
| Swapchain | `default_swapchain_desc(width, height)` |
| Render graph | `graph_resource_desc(kind, width, height, format)`, `graph_pass_desc()`, `graph_pass_desc_set_color(desc, resource)`, `graph_pass_desc_set_depth(desc, resource)`, `graph_pass_desc_add_read(desc, resource)`, `graph_pass_desc_add_dependency(desc, pass)` |
| Vertex layouts | `default_vertex_layout_desc()`, `vertex_format_size(format)`, `vertex_layout_add_attribute(desc, location, format, offset)`, `vertex_layout_is_valid(desc)`, `vertex_layout_position()`, `vertex_layout_position_color()`, `vertex_layout_position_uv()`, `vertex_layout_position_uv_normal()` |
| Material | `default_material_params()`, `material_params_write(params, out, offset)` |
| Packing | `mat4_write(m, out, offset)` (16 column-major floats), `vec4_write(v, out, offset)` (4 floats), `scene_mvp(camera, model)`, `scene_write_push_constants(mvp, model, out)` (128 bytes), `scene_write_camera_model(camera, model, out)`, `quad_2d_matrix(x, y, width, height)`, `sprite_write_push_constants(transform, tint, out)` (80 bytes) |
| High-level helpers | `create_storage_buffer(device, size)`, `create_quad_mesh(device)`, `draw_scene_mesh(encoder, pipeline, mesh, material, camera, model)`, `texture_convert_pixels(src_format, dst_format, src, dst, width, height)` |

Notes on selected helpers:

- `scene_mvp(camera, model)` returns `camera_view_projection(camera) * model`.
  `scene_write_push_constants` writes `mvp` then `model` as two column-major
  mat4 values at offsets 0 and 64 (128 bytes). `scene_write_camera_model`
  combines the two.
- `quad_2d_matrix(x, y, width, height)` maps the unit quad from
  `create_quad_mesh` into the clip-space rectangle `[x, x+width] x [y,
  y+height]`. Values are already clip-space coordinates, not pixels, and no
  viewport conversion is applied.
- `create_quad_mesh(device)` creates a shared unit quad with positions in
  `[0, 1]`, UVs, Uint16 indices, and the stride-20 position+UV layout. Use it
  with `vertex_layout_position_uv()`.
- `draw_scene_mesh` binds the material set 0, binds the pipeline, binds the mesh
  buffers at binding 0, pushes the 128-byte scene block, and draws one
  instance. The pipeline must be compatible with the active pass and use the
  material's pipeline layout (or an equivalent one). Failures are also recorded
  on the encoder.
- The packing helpers return silently on a null pointer or negative offset.

## Classes

### Instance

```nirqoba
static Instance.create() -> Instance
static Instance.create_with(BackendKind backend) -> Instance

is_valid() -> bool
last_error() -> GraphicsError
backend_kind() -> BackendKind
adapter_count() -> int32
adapter_info(int32 index) -> AdapterInfo
request_adapter() -> Adapter
select_adapter(int32 index) -> Adapter
create_surface(ptr void native_handle) -> Surface
destroy() -> void
```

`create()` resolves `Auto` (to Vulkan); `create_with(backend)` selects a
specific backend. `request_adapter()` prefers discrete, then integrated, then
other adapters that have a graphics queue. `select_adapter(index)` picks an
explicit index; an out-of-range index fails with `InvalidArgument`, and an
adapter without a graphics queue fails with `Unsupported`. `adapter_info` on an
out-of-range index returns a zeroed description. `create_surface` takes an
opaque native handle (on Windows, the `HWND` from the SDK `win32` package); a
null handle fails with `InvalidArgument`, an instance without the required
surface extensions fails with `ExtensionUnavailable`, and platforms without
native surface support report `Unsupported`.

### Adapter

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
index() -> int32
info() -> AdapterInfo
request_device() -> Device
request_device_with_priority(float priority) -> Device
destroy() -> void
```

`request_device_with_priority` passes a queue priority in 0.0..1.0; out-of-range
values are rejected.

### Device

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
capabilities() -> DeviceCapabilities
info() -> DeviceInfo
graphics_queue() -> Queue
compute_queue() -> Queue
transfer_queue() -> Queue

create_buffer(BufferDesc desc) -> Buffer
create_image(ImageDesc desc) -> Image
create_sampler(SamplerDesc desc) -> Sampler
create_texture(ImageDesc desc, borrow ptr uint8 pixels,
               uint64 byte_count, SamplerDesc sampler) -> Texture
create_render_target(RenderTargetDesc desc) -> RenderTarget
create_render_target_with_sampler(RenderTargetDesc desc,
                                  SamplerDesc sampler) -> RenderTarget
create_depth_image(int32 width, int32 height) -> Image

create_shader(string path) -> Shader
create_shader_from_bytes(ShaderStage stage, borrow ptr uint8 data,
                         uint64 size) -> Shader
create_bind_group_layout(BindGroupLayoutDesc desc) -> BindGroupLayout
create_pipeline_layout(uint32 push_constant_size) -> PipelineLayout
create_pipeline_layout_1(borrow ptr BindGroupLayout l0,
                         uint32 push_constant_size) -> PipelineLayout
create_pipeline_layout_2(borrow ptr BindGroupLayout l0,
                         borrow ptr BindGroupLayout l1,
                         uint32 push_constant_size) -> PipelineLayout
create_pipeline_layout_3(borrow ptr BindGroupLayout l0,
                         borrow ptr BindGroupLayout l1,
                         borrow ptr BindGroupLayout l2,
                         uint32 push_constant_size) -> PipelineLayout
create_bind_group(borrow ptr PipelineLayout layout,
                  uint32 set_index) -> BindGroup

create_pipeline_cache() -> PipelineCache
load_pipeline_cache(string path) -> PipelineCache
create_graphics_pipeline(borrow ptr PipelineLayout layout,
                         borrow ptr Shader vertex_shader,
                         borrow ptr Shader fragment_shader,
                         PipelineDesc desc) -> Pipeline
create_graphics_pipeline_cached(borrow ptr PipelineCache cache,
                                borrow ptr PipelineLayout layout,
                                borrow ptr Shader vertex_shader,
                                borrow ptr Shader fragment_shader,
                                PipelineDesc desc) -> Pipeline
create_compute_pipeline(borrow ptr Shader shader,
                        borrow ptr PipelineLayout layout) -> Pipeline
create_compute_pipeline_cached(borrow ptr Shader shader,
                               borrow ptr PipelineLayout layout,
                               borrow ptr PipelineCache cache) -> Pipeline

create_command_encoder() -> CommandEncoder
create_gpu_timer() -> GpuTimer
create_post_process(borrow ptr Shader fragment_shader,
                    borrow ptr PipelineLayout layout,
                    ImageFormat color_format) -> PostProcess
create_swapchain(borrow ptr Surface surface,
                 SwapchainDesc desc) -> Swapchain

deferred_resource_count() -> int32
process_deferred() -> GraphicsError
flush_deferred() -> GraphicsError
resource_stats() -> ResourceStats
memory_policy() -> MemoryPolicy
set_memory_policy(MemoryPolicy policy) -> GraphicsError
memory_stats() -> MemoryStats
trim_memory() -> uint64
format_support(ImageFormat format) -> FormatSupport
wait_idle() -> GraphicsError
destroy() -> void
```

- Queue views (`graphics_queue`, `compute_queue`, `transfer_queue`) are
  non-owning handles to queues owned by the device. Queue family selection
  prefers a dedicated transfer family for transfer, a compute-capable family
  for compute, and the graphics family as fallback.
- `create_texture` allocates an image and view, uploads the base level from
  the caller's pixels (copied), creates the sampler, and returns a `Texture`
  that binds them as a combined image sampler. `byte_count` must equal the
  base-level byte size. `create_render_target_with_sampler` uses the supplied
  sampler for sampling the color attachment; the plain variant uses the
  default sampler.
- `create_pipeline_layout(push_constant_size)` creates a layout with no
  descriptor sets; `_1`, `_2`, and `_3` add one, two, or three bind group
  layouts for sets 0..2. `push_constant_size` must cover the static push
  constant range used by the shaders bound to pipelines created from the
  layout (0 or a multiple of 4, within the device limit).
- `create_graphics_pipeline` requires a valid vertex- and fragment-stage
  shader and a layout compatible with them. `create_compute_pipeline` requires
  a compute-stage shader. The `_cached` variants use the supplied
  `PipelineCache`. Pipeline creation failures report
  `PipelineCreationFailed` (or `InvalidArgument` for mismatched inputs).
- `create_command_encoder` returns an encoder with its own recording state.
  `create_gpu_timer` returns a timestamp query pair; if timestamps are not
  supported the handle is invalid with `Unsupported`.
- `create_post_process` requires a fragment shader, a layout with a set-0
  binding, and a non-depth color format; other formats or a vertex shader are
  rejected.
- `create_swapchain` requires a valid surface and positive extent. FIFO is the
  only accepted present mode; `Immediate` and `Mailbox` report `Unsupported`.
- `deferred_resource_count()` reports parked resources awaiting completion.
  `process_deferred()` polls without blocking and releases completed work;
  `flush_deferred()` waits on pending fences and then releases. The deferred
  table holds at most 64 parked resources and 16 pending transfers; when it is
  full the device flushes before parking. `Device.destroy()` waits for pending
  work and releases everything before destroying the device.
- `memory_policy()` / `set_memory_policy(policy)` read and replace the memory
  pool policy. Policies are validated, not clamped: `block_bytes` below
  `GFX_MEMORY_MIN_BLOCK_BYTES`, `max_block_bytes` below `block_bytes`, a zero
  `dedicated_threshold`, or a negative `max_empty_blocks` return
  `InvalidArgument` and leave the policy unchanged. The test backend (which
  has no GPU memory pools) returns `Unsupported` from `set_memory_policy`,
  the default policy from `memory_policy()`, and zeroed stats from
  `memory_stats()`. An invalid device reports `InvalidState` on
  `set_memory_policy`, the default policy from `memory_policy()`, zeroed stats
  from `memory_stats()`, and `0` from `trim_memory()`.
- `memory_stats()` reports `MemoryStats` for the whole device, including
  internal staging allocations. `trim_memory()` releases every empty pooled
  block back to the driver regardless of the retention policy and returns the
  released byte count; live blocks, dedicated blocks, and pending staging work
  are unaffected. Creating a block that exceeds the effective budget or the
  memory heap returns `OutOfMemory` after empty pooled blocks have been
  reclaimed; a pooled request may use a smaller page-aligned block as a tight
  fallback.
- `format_support(format)` queries image format support and limits for the
  device (see the usage validation rules above). On the test backend it reports
  the deterministic table; on an invalid device or for an unknown format it
  returns zeroed `FormatSupport`; a missing format-properties entry point
  reports no support. `create_image` and `create_texture` validate explicit
  usage against these features; `Image.usage()` reports the usage bits that
  were requested (the resolved default combination when the descriptor used
  `GFX_IMAGE_USAGE_DEFAULT`) or zero for a failed creation.

### Queue

```nirqoba
is_valid() -> bool
kind() -> QueueKind
family_index() -> int32
destroy() -> void
```

A non-owning view; `destroy()` only invalidates the handle.

### Surface

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
destroy() -> void
```

Owns the native window-system surface. Destroy it after swapchains created
from it and before the instance.

### Swapchain

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
width() -> int32
height() -> int32
format() -> ImageFormat
present_mode() -> PresentMode
image_count() -> int32
frames_in_flight() -> int32
is_minimized() -> bool
recreate(int32 width, int32 height) -> GraphicsError
acquire_frame() -> Frame
destroy() -> void
```

The swapchain uses the surface's current extent when defined (on Win32 this is
the window client area), clamped to the surface capabilities. It uses FIFO
presentation and a sRGB format preferred by the surface (for example
`Bgra8Srgb`). `frames_in_flight` must be 1 or 2.

`acquire_frame()` returns an invalid `Frame` with `SwapchainOutOfDate` when the
swapchain must be recreated. `is_minimized()` reports a zero-extent surface.
`recreate(width, height)` waits for device idle, rebuilds the swapchain and its
synchronization objects, and returns an error; while minimized it succeeds with
a non-valid swapchain (`image_count() == 0`, extent 0x0) and `acquire_frame`
reports `SwapchainOutOfDate`. Frames and encoders that were live across a
`recreate` become invalid: `Frame.present()` and `CommandEncoder.submit()` on
them report `InvalidState`.

### Frame

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
image_index() -> int32
width() -> int32
height() -> int32
present() -> GraphicsError
destroy() -> void
```

An acquired frame owns the swapchain image for one frame. Present it after the
encoder submission that draws into it. If presenting reports
`SwapchainOutOfDate`, wait for the encoder and recreate the swapchain.

### Buffer

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
size() -> uint64
kind() -> BufferKind
is_host_visible() -> bool
is_device_local() -> bool
is_mapped() -> bool
memory_type_index() -> int32
memory_alignment() -> uint64
map() -> GraphicsError
unmap() -> void
write(uint64 offset, borrow ptr uint8 data, uint64 size) -> GraphicsError
read(uint64 offset, borrow mut ptr uint8 out_data, uint64 size) -> GraphicsError
upload(borrow ptr uint8 data, uint64 size) -> GraphicsError
download(borrow mut ptr uint8 out_data, uint64 size) -> GraphicsError
upload_async(borrow ptr uint8 data, uint64 size) -> GraphicsError
destroy() -> void
```

- `map` maps the whole buffer for host access; repeated successful `map` calls
  are allowed. `write` and `read` require an active mapping and reject null
  pointers, zero sizes, or out-of-range spans with `InvalidArgument`; using
  them unmapped reports `InvalidState`. `unmap` is safe when unmapped.
- `upload` and `download` are self-contained synchronous transfers that do not
  require `map()`. Buffers with host-visible memory are copied directly;
  otherwise an internal staging allocation and a one-time transfer submission
  are used. `size` must match the buffer size.
- `upload_async` copies into internal staging and submits a transfer. Destroying
  the buffer while it is pending invalidates the handle immediately and parks
  the native objects until completion (`deferred_bytes`). On UMA adapters a
  device-local request may still receive host-visible memory, in which case
  direct mapping paths are used.

### Image, ImageView, Sampler, and Texture

```nirqoba
// Image
is_valid() -> bool
last_error() -> GraphicsError
width() -> int32
height() -> int32
mip_levels() -> int32
format() -> ImageFormat
usage() -> uint32
memory_type_index() -> int32
allocation_size() -> uint64
create_view() -> ImageView
create_aspect_view(ImageAspect aspect) -> ImageView
upload(borrow ptr uint8 data, uint64 size) -> GraphicsError
readback(borrow mut ptr uint8 out_data, uint64 size) -> GraphicsError
generate_mipmaps() -> GraphicsError
destroy() -> void

// ImageView
is_valid() -> bool
last_error() -> GraphicsError
width() -> int32
height() -> int32
format() -> ImageFormat
aspect() -> ImageAspect
destroy() -> void

// Sampler
is_valid() -> bool
last_error() -> GraphicsError
max_anisotropy() -> float
destroy() -> void

// Texture
is_valid() -> bool
last_error() -> GraphicsError
width() -> int32
height() -> int32
format() -> ImageFormat
upload(borrow ptr uint8 pixels, uint64 byte_count) -> GraphicsError
bind(borrow ptr BindGroup group, uint32 binding) -> GraphicsError
destroy() -> void
```

- `Image.upload` and `readback` cover the base mip level only and require the
  exact base-level byte size (`width * height * image_format_bytes_per_pixel`).
  The image ends in a shader-read layout after upload; readback restores that
  layout. `usage()` returns the requested usage bits (`0` for an invalid or
  failed image). For combined depth/stencil formats, upload and readback
  transfer the depth aspect only (4 bytes per pixel; stencil data is not
  uploaded or read back, and the packed bit layout for readback is
  implementation-defined). Upload and readback require the corresponding
  transfer usage bits in an explicit usage combination.
- Explicit `GFX_IMAGE_USAGE_STORAGE` is validated at image creation against the
  format features, but storage-image descriptor bindings are not yet
  implemented in this release (see `docs/limitations.md`).
- `generate_mipmaps` fills upper levels for 8-bit RGBA8/BGRA8 UNORM/sRGB images
  with linear blits and needs `vkCmdBlitImage`; other formats report
  `Unsupported`. There is no public readback of non-base levels.
- `Image.create_view` creates a 2D view for the full mip chain. Views of depth
  images can be used as depth attachments but are rejected for bind group image
  updates. The view aspect follows the format: `Color` for color formats,
  `Depth` for `Depth32Float`, and `DepthStencil` for combined formats.
  `create_aspect_view(aspect)` selects an aspect explicitly: color images allow
  only `Color`, `Depth32Float` allows only `Depth`, and combined formats allow
  `Depth`, `Stencil`, or `DepthStencil`. A mismatched aspect returns a destroyed
  view with `last_error().kind == InvalidArgument`; a destroyed/invalid image
  returns `InvalidState`. `view.aspect()` reports the view's aspect. Aspect
  views are for transfer, readback, and inspection; render-pass depth
  attachments require a full-aspect depth view (`Depth` for `Depth32Float`,
  `DepthStencil` for combined formats).
- A `Texture` owns an image, a view, and a sampler. `upload` replaces its base
  level; `bind(group, binding)` is a convenience for
  `group.update_image_sampler(binding, texture image view, texture sampler)`.
- `texture_convert_pixels(src_format, dst_format, src, dst, width, height)`
  converts between 8-bit UNORM and sRGB RGBA8/BGRA8 layouts (channel order and
  alpha preserved) on the CPU. It does not decode or encode sRGB, does not read
  `Rgba32Float` sources, and does not convert sRGB to `Rgba32Float`; source and
  destination must not overlap.

### RenderTarget

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
width() -> int32
height() -> int32
color_format() -> ImageFormat
depth_format() -> ImageFormat
has_depth() -> bool
upload_color(borrow ptr uint8 pixels, uint64 byte_count) -> GraphicsError
read_color(borrow mut ptr uint8 out_data, uint64 byte_count) -> GraphicsError
read_depth(borrow mut ptr uint8 out_data, uint64 byte_count) -> GraphicsError
bind_color_texture(borrow ptr BindGroup group, uint32 binding) -> GraphicsError
destroy() -> void
```

A render target owns a sampleable color attachment and, when requested, a
depth-class attachment (`Depth32Float`, `Depth24UnormStencil8`, or
`Depth32FloatStencil8`) with a depth view. `upload_color` writes the base color
level (exact byte count); `read_color` reads base-level color bytes;
`read_depth` reads depth bytes (4 per pixel, including combined formats where
the depth aspect is copied and the stencil aspect is not read back) and reports
`InvalidState`/`InvalidArgument`/`Unsupported` when the target has no depth,
the size is wrong, or the needed transfer feature is unavailable. The depth
attachment is created with `DEPTH_STENCIL_ATTACHMENT | TRANSFER_SRC` usage, so
target creation reports `Unsupported` if the device lacks transfer-source
support for the chosen depth format. For combined formats the render pass uses
`LOAD`/`CLEAR` and `STORE` for both the depth and stencil load/store ops.
`bind_color_texture` binds the target's color view and sampler as a combined
image sampler in a compatible bind group. Initialization validates dimensions
and formats before allocating; a failure part-way (for example an anisotropic
sampler returning `Unsupported`) rolls back acquired objects, and the cumulative
allocation count still reflects a color attachment that was genuinely
allocated before rollback.

### Shader, BindGroupLayout, PipelineLayout, BindGroup, PipelineCache, and Pipeline

```nirqoba
// Shader
is_valid() -> bool
last_error() -> GraphicsError
stage() -> ShaderStage
word_count() -> uint32
destroy() -> void

// BindGroupLayout
is_valid() -> bool
last_error() -> GraphicsError
binding_count() -> int32
destroy() -> void

// PipelineLayout
is_valid() -> bool
last_error() -> GraphicsError
set_layout_count() -> int32
push_constant_size() -> uint32
destroy() -> void

// BindGroup
is_valid() -> bool
last_error() -> GraphicsError
set_index() -> uint32
is_complete() -> bool
update_buffer(uint32 binding, borrow ptr Buffer buffer,
              uint64 offset, uint64 range) -> GraphicsError
update_image_sampler(uint32 binding, borrow ptr ImageView view,
                     borrow ptr Sampler sampler) -> GraphicsError
update_image(uint32 binding, borrow ptr ImageView view) -> GraphicsError
update_sampler(uint32 binding, borrow ptr Sampler sampler) -> GraphicsError
destroy() -> void

// PipelineCache
is_valid() -> bool
last_error() -> GraphicsError
size() -> uint64
save(string path) -> GraphicsError
destroy() -> void

// Pipeline
is_valid() -> bool
last_error() -> GraphicsError
color_format() -> ImageFormat
uses_depth() -> bool
topology() -> PrimitiveTopology
is_cached() -> bool
is_compute() -> bool
destroy() -> void
```

- `Shader.create_shader(path)` loads a SPIR-V binary from a file;
  `create_shader_from_bytes(stage, data, size)` loads from memory. Missing,
  unreadable, truncated, or bad-magic modules report `ShaderLoadFailed` (with a
  nonzero code); a module whose execution model does not match `stage` reports
  `InvalidArgument`; unsupported shader capabilities or execution models report
  `Unsupported`.
- A `BindGroup` is created from a pipeline layout and a set index. Each update
  must target a binding declared at that set with the matching descriptor kind:
  `update_buffer` for uniform/storage buffers (offset and range must fit), and
  `update_image_sampler`, `update_image`, or `update_sampler` for image/sampler
  kinds. `is_complete()` is true once every declared binding in the set has
  been populated. Depth-format views and storage-image descriptors are
  rejected.
- `PipelineCache.save(path)` writes the cache blob and reports a failed
  `GraphicsError` if serialization is unsupported or the file cannot be
  written. `load_pipeline_cache(path)` loads one, reporting an invalid handle
  on failure. Caches are validated against the current driver/device data.
- `Pipeline` reports its configured color format, topology, whether depth is
  used (`uses_depth()` equals `PipelineDesc.depth_test`), the depth attachment
  format (`depth_format()`, defaulting to `Depth32Float`; compute pipelines
  report `Rgba8Unorm`), whether it was created through a cached variant, and
  whether it is a compute pipeline.

### CommandEncoder

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
is_recording() -> bool
is_submitted() -> bool
is_complete() -> bool

begin_render_pass(borrow ptr ImageView color, RenderPassDesc desc) -> GraphicsError
begin_render_pass_with_depth(borrow ptr ImageView color,
                             borrow ptr ImageView depth,
                             RenderPassDesc desc) -> GraphicsError
begin_render_target_pass(borrow ptr RenderTarget target,
                         RenderPassDesc desc) -> GraphicsError
begin_render_pass_frame(borrow ptr Frame frame,
                        RenderPassDesc desc) -> GraphicsError
begin_render_pass_frame_with_depth(borrow ptr Frame frame,
                                   borrow ptr ImageView depth,
                                   RenderPassDesc desc) -> GraphicsError
end_render_pass() -> GraphicsError

bind_pipeline(borrow ptr Pipeline pipeline) -> GraphicsError
bind_group(uint32 set_index, borrow ptr BindGroup group) -> GraphicsError
bind_vertex_buffer(uint32 binding, borrow ptr Buffer buffer,
                   uint64 offset) -> GraphicsError
bind_index_buffer(borrow ptr Buffer buffer, uint64 offset,
                  IndexType index_type) -> GraphicsError
set_viewport(float x, float y, float width, float height,
             float min_depth, float max_depth) -> GraphicsError
set_scissor(int32 x, int32 y, int32 width, int32 height) -> GraphicsError
push_constants(uint32 offset, uint32 size, borrow ptr uint8 data) -> GraphicsError

draw(uint32 vertex_count, uint32 instance_count,
     uint32 first_vertex, uint32 first_instance) -> GraphicsError
draw_indexed(uint32 index_count, uint32 instance_count,
             uint32 first_index, int32 vertex_offset,
             uint32 first_instance) -> GraphicsError
dispatch(uint32 group_count_x, uint32 group_count_y,
         uint32 group_count_z) -> GraphicsError
compute_barrier() -> GraphicsError
compute_to_graphics_barrier() -> GraphicsError
stats() -> RenderStats

start_timer(borrow ptr GpuTimer timer) -> GraphicsError
end_timer(borrow ptr GpuTimer timer) -> GraphicsError

end() -> GraphicsError
submit() -> GraphicsError
wait() -> GraphicsError
submit_and_wait() -> GraphicsError
destroy() -> void
```

Recording model:

- An encoder is created idle (recording, outside a pass), ends with `end()`,
  can be submitted once, and can then be waited on. `submit_and_wait()` is the
  synchronous combination. After `end()`/submission, further recording reports
  `InvalidState`. `is_recording()`, `is_submitted()`, and `is_complete()`
  report the lifecycle state.
- A render pass begins with one of the five `begin_*` variants and must end
  with `end_render_pass()` before another pass or an end. At most 8 render
  passes may be recorded per encoder (including the implicit pass recorded by
  `PostProcess.apply`). Graphics binding, push-constant, draw, viewport, and
  scissor commands require an active pass. Compute dispatch, compute barriers,
  and timer commands require the encoder to be recording and outside a pass.
- `begin_render_pass`/`with_depth` render into image views (color format
  must be a non-depth format; optional depth-class depth view when
  `desc.use_depth` is true); `begin_render_target_pass` uses the target's own
  color and optional depth attachments according to `desc.use_depth`; the frame
  variants render into the acquired swapchain image and optional depth view.
  Supplying a depth view with `use_depth = false`, omitting one with
  `use_depth = true`, passing a non-depth color view, or passing a depth view
  whose aspect does not cover the format's full aspect (`Depth` for
  `Depth32Float`, `DepthStencil` for combined formats) reports
  `InvalidArgument`.
- `bind_pipeline` requires the pipeline's `uses_depth()` and `depth_format()`
  to match the pass's `desc.use_depth` and depth attachment format; a mismatch
  reports `InvalidArgument`. `bind_group` requires
  a set index present in the bound pipeline layout and a compatible group.
  `bind_vertex_buffer` offsets must be aligned and within the buffer; index
  buffers must be `Uint16` or `Uint32` compatible. Default viewport and scissor
  cover the pass attachments when not overridden.
- `push_constants` validates `offset` and `size` are multiples of 4, `size` is
  nonzero, and `offset + size` fits the bound pipeline layout's
  `push_constant_size`; violations report `InvalidArgument`. The library does
  not infer shader push-constant ranges, so the layout size must be at least
  the static range your shaders use.
- `draw` and `draw_indexed` require a graphics pipeline and valid vertex/index
  bindings. `dispatch` requires a compute pipeline and nonzero group counts.
  `compute_barrier` orders storage-buffer writes between dispatches;
  `compute_to_graphics_barrier` makes compute writes visible to later graphics
  work in the same encoder.
- Timers: `start_timer` records the start timestamp for that timer and
  `end_timer` records the end; both are rejected inside a render pass, ending
  without starting, ending a different timer, or starting a second open timer
  on the same encoder. Timer handles cannot be reused across an unfinished
  pair.
- `stats()` returns the encoder's recorded command counts.
- Destroying an encoder before submission abandons it and releases its
  resources; this is safe. Frames/encoders live across `Swapchain.recreate`
  become stale and reject `submit()`/`present()` with `InvalidState`.

### RenderGraph

```nirqoba
static RenderGraph.create() -> RenderGraph

is_valid() -> bool
last_error() -> GraphicsError
resource_count() -> int32
pass_count() -> int32
is_compiled() -> bool
resource_desc(int32 index) -> GraphResourceDesc
add_resource(GraphResourceDesc desc) -> int32
add_color_resource(int32 width, int32 height, ImageFormat format) -> int32
add_depth_resource(int32 width, int32 height) -> int32
add_texture_resource(int32 width, int32 height, ImageFormat format) -> int32
add_pass(GraphPassDesc desc) -> int32
compile() -> GraphicsError
execution_order(int32 index) -> int32
pass_dependency_count(int32 pass) -> int32
pass_dependency(int32 pass, int32 index) -> int32
transition_count() -> int32
transition(int32 index) -> GraphTransition
destroy() -> void
```

`add_*` returns the new resource or pass index, or `-1` on a validation or
capacity failure with `last_error()` set. Successful additions clear the last
error. `resource_desc` returns a zero-extent color description for an
out-of-range index. `compile()` derives dependencies (read-after-write,
write-after-read, write-after-write, plus explicit `depends_on` entries),
rejects cycles, read-before-write hazards, invalid pass references, and
resources with wrong kinds, and produces a deterministic execution order,
dependency lists, and an image-layout transition plan (`Undefined` to first
use, then between subsequent attachment/shader-read uses). Out-of-range query
indices return `-1` or a zeroed transition.

The graph is a planner only. It allocates no images, aliases no memory, and
inserts no barriers or layout transitions into an encoder. Applications use the
plan to record passes themselves through `CommandEncoder`.

### Mesh

```nirqoba
static Mesh.create(borrow ptr Device device, borrow ptr uint8 vertex_data,
                   uint32 vertex_count, uint32 vertex_stride,
                   PrimitiveTopology topology) -> Mesh
static Mesh.create_indexed(borrow ptr Device device,
                           borrow ptr uint8 vertex_data, uint32 vertex_count,
                           uint32 vertex_stride, borrow ptr uint8 index_data,
                           uint32 index_count, IndexType index_type,
                           PrimitiveTopology topology) -> Mesh

is_valid() -> bool
last_error() -> GraphicsError
vertex_count() -> uint32
index_count() -> uint32
vertex_stride() -> uint32
topology() -> PrimitiveTopology
index_type() -> IndexType
is_indexed() -> bool
bind(borrow ptr CommandEncoder encoder) -> GraphicsError
draw(borrow ptr CommandEncoder encoder) -> GraphicsError
draw_instanced(borrow ptr CommandEncoder encoder,
               uint32 instance_count) -> GraphicsError
destroy() -> void
```

The vertex and index data are copied into library-owned buffers, so the caller
may release or reuse them immediately. `bind()` binds the vertex buffer at
binding 0 and, for indexed meshes, the index buffer at offset 0. `draw()` binds
them itself if needed and draws one instance (`vertex_count` or `index_count`);
`draw_instanced` draws `instance_count` instances. These must be called inside
an active render pass with a compatible pipeline bound. For a non-indexed mesh
`index_count()` is 0 and `index_type()` returns a default value.

### Material

```nirqoba
static Material.create(borrow ptr Device device,
                       MaterialParams params) -> Material
static Material.create_textured(borrow ptr Device device,
                                MaterialParams params,
                                borrow ptr uint8 pixels, uint64 byte_count,
                                int32 width, int32 height,
                                SamplerDesc sampler) -> Material

is_valid() -> bool
last_error() -> GraphicsError
params() -> MaterialParams
set_params(MaterialParams params) -> GraphicsError
set_albedo(borrow ptr uint8 pixels, uint64 byte_count) -> GraphicsError
bind(borrow ptr CommandEncoder encoder) -> GraphicsError
create_pipeline(borrow ptr Device device, borrow ptr Shader vertex_shader,
                borrow ptr Shader fragment_shader,
                PipelineDesc desc) -> Pipeline
destroy() -> void
```

A material owns a texture (RGBA8 albedo, sampler), a uniform buffer holding the
material parameters, a set-0 bind group, and a pipeline layout: binding 0 is
the albedo combined image sampler and binding 1 is the parameter uniform
buffer, both fragment-visible, with no push constants. `create` uses a 1x1
white albedo and the default sampler; `create_textured` copies
`width * height * 4` bytes of caller-supplied RGBA8 pixels (`byte_count` must
match exactly). `set_params` rewrites the uniform buffer; `set_albedo` replaces
the albedo base level with the same byte-count rule. `bind(encoder)` binds the
material's set 0. `create_pipeline` builds a graphics pipeline using the
material's layout; the resulting pipeline must still match the target pass's
color format and depth usage. The built-in `material.frag.spv` shades with one
fixed light at +Z (`0.25 + 0.75 * max(dot(n, l), 0)`) plus additive emissive;
roughness and metallic are stored for custom shaders and are not used by the
built-in BRDF. Each material owns its layout and texture, so pipelines are per
material; there is no batching path.

### GpuTimer

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
read() -> GpuTiming
destroy() -> void
```

`read()` is non-blocking. It returns `available = false` (with `elapsed_ms = 0`)
when no pair has been recorded, when the pair is still pending, or when the
timer is invalid; a successful pending read does not set an error. Once the
submission containing the recorded pair has completed (for example after
`submit_and_wait()` or `Device.wait_idle()`), `read()` returns
`available = true`, raw `start_ticks`/`end_ticks`, and `elapsed_ms` computed
with the device's `timestamp_period_ns`. A completed `CommandEncoder` rejects
recording. There is no blocking read and each pair yields one sample.

### PostProcess

```nirqoba
is_valid() -> bool
last_error() -> GraphicsError
color_format() -> ImageFormat
apply(borrow ptr CommandEncoder encoder, borrow ptr RenderTarget target,
      borrow ptr BindGroup group) -> GraphicsError
destroy() -> void
```

A post-process owns a full-screen-triangle graphics pipeline (vertex shader
supplied internally, caller's fragment shader) created for one color format and
one pipeline layout. `apply` records a pass into `target` without clearing it:
the target must be color-only (no depth) with the same color format as the
post-process, the group must be a complete set-0 bind group compatible with the
layout, and the encoder must be recording outside a pass. Successful application
records one render pass and one draw (reflected in `stats()`). There is no
built-in effect chain, ping-pong helper, or blending.

## Submodules

Every submodule is imported as `nirqoba_graphics.<name>` and returns aliases of
the root types. Only the functions listed below are defined in the submodule
itself; everything else is reached through the root import.

| Module | Aliases | Functions |
| --- | --- | --- |
| `buffer` | `GraphicsError`, `ErrorKind`, `BufferKind`, `BufferDesc`, `Buffer`, `ResourceStats` | `buffer_desc(size, kind, host_visible)`, `readback_buffer_desc(size)`, `buffer_module_version()` |
| `compute` | `GraphicsError`, `ErrorKind`, `BufferKind`, `BufferDesc`, `Buffer`, `ResourceStats`, `Shader`, `ShaderStage`, `DescriptorKind`, `DescriptorBindingDesc`, `BindGroupLayoutDesc`, `BindGroupLayout`, `PipelineLayout`, `BindGroup`, `PipelineCache`, `Pipeline`, `CommandEncoder` | `storage_buffer_desc(size)`, `create_storage_buffer(device, size)`, `empty_bind_group_layout_desc()`, `bind_group_layout_add_binding(desc, binding, kind, stage)`, `create_compute_pipeline(device, shader, layout)`, `create_compute_pipeline_cached(device, shader, layout, cache)`, `dispatch(encoder, x, y, z)`, `compute_barrier(encoder)`, `compute_to_graphics_barrier(encoder)`, `readback_storage_buffer(buffer, out_data, size)`, `compute_module_version()` |
| `core` | `GraphicsError`, `ErrorKind`, `BackendKind`, `BackendInfo`, `AdapterInfo`, `DeviceCapabilities`, `DeviceInfo`, `QueueKind`, `Instance`, `Adapter`, `Device`, `Queue`, `Surface` | `create_instance()`, `create_instance_with(backend)`, `make_error(kind, code)`, `failed(error)`, `core_module_version()` |
| `material` | `GraphicsError`, `ErrorKind`, `Material`, `MaterialParams` | `default_material_params()`, `create_material(device, params)`, `create_textured_material(device, params, pixels, byte_count, width, height, sampler)`, `material_module_version()` |
| `math` | `Vec3`/`Vec4`/`Mat4` (`math3d`), `Quat`, `Transform`, `Camera`, `GraphicsError`, `ErrorKind` | `vec3_new`, `vec3_zero`, `vec4_new`, `mat4_identity`, `mat4_mul`, `mat4_translate`, `mat4_rotate_x/y/z`, `mat4_rotate_axis`, `perspective_vk`, `look_at_vk`, `mat4_ortho_vk`, `quat_*`, `transform_*`, `camera_perspective`, `camera_perspective_look_at`, `camera_orthographic_look_at`, `camera_view`, `camera_projection`, `camera_view_projection`, `camera_is_valid`, `math_module_version()` |
| `mesh` | `GraphicsError`, `ErrorKind`, `Mesh`, `VertexLayoutDesc`, `VertexAttributeDesc`, `VertexBindingDesc`, `VertexFormat`, `PrimitiveTopology`, `IndexType`, `CullMode`, `FrontFace` | `default_vertex_layout_desc()`, `vertex_format_size(format)`, `vertex_layout_add_attribute(desc, location, format, offset)`, `vertex_layout_is_valid(desc)`, `vertex_layout_position()`, `vertex_layout_position_color()`, `vertex_layout_position_uv()`, `vertex_layout_position_uv_normal()`, `create_mesh(device, vertex_data, vertex_count, vertex_stride, topology)`, `create_indexed_mesh(device, vertex_data, vertex_count, vertex_stride, index_data, index_count, index_type, topology)`, `create_quad_mesh(device)`, `mesh_module_version()` |
| `render` | `GraphicsError`, `ErrorKind`, `DeviceCapabilities`, `IndexType`, `RenderPassDesc`, `RenderTarget`, `RenderTargetDesc`, `CommandEncoder`, `Frame`, `Swapchain`, `SwapchainDesc`, `PresentMode`, `RenderGraph`, `GraphResourceKind`, `GraphImageLayout`, `GraphResourceDesc`, `GraphPassDesc`, `GraphTransition`, `RenderStats`, `GpuTiming`, `GpuTimer`, `PostProcess` | `default_render_pass_desc()`, `default_render_target_desc()`, `render_target_desc(width, height, color_format, with_depth)`, `default_swapchain_desc(width, height)`, `create_render_graph()`, `graph_resource_desc(kind, width, height, format)`, `graph_pass_desc()`, `graph_pass_desc_set_color(desc, resource)`, `graph_pass_desc_add_read(desc, resource)`, `empty_render_stats()`, `empty_gpu_timing()`, `render_module_version()` |
| `shader` | `GraphicsError`, `ErrorKind`, `Shader`, `ShaderStage`, `DescriptorKind`, `DescriptorBindingDesc`, `BindGroupLayoutDesc`, `BindGroupLayout`, `PipelineLayout`, `BindGroup`, `PrimitiveTopology`, `CullMode`, `FrontFace`, `VertexFormat`, `VertexBindingDesc`, `VertexAttributeDesc`, `PipelineDesc`, `PipelineCache`, `Pipeline` | `empty_bind_group_layout_desc()`, `bind_group_layout_add_binding(desc, binding, kind, stage)`, `vertex_binding_desc(binding, stride, instanced)`, `vertex_attribute_desc(location, binding, format, offset)`, `default_pipeline_desc()`, `pipeline_desc_add_vertex_binding(desc, binding)`, `pipeline_desc_add_vertex_attribute(desc, attribute)`, `shader_module_version()` |
| `surface` | `GraphicsError`, `ErrorKind`, `Surface`, `Swapchain`, `SwapchainDesc`, `PresentMode`, `Frame` | `default_swapchain_desc(width, height)`, `surface_module_version()` |
| `texture` | `GraphicsError`, `ErrorKind`, `ImageFormat`, `ImageDesc`, `Image`, `ImageView`, `Filter`, `AddressMode`, `SamplerDesc`, `Sampler`, `Texture`, `ResourceStats`, `GpuTiming` | `image_desc(width, height, mip_levels, format)`, `default_sampler_desc()`, `depth_image_desc(width, height)`, `convert_pixels(src_format, dst_format, src, dst, width, height)`, `texture_module_version()` |
| `vulkan` | `GraphicsError`, `ErrorKind`, `BackendKind`, `BackendInfo`, `AdapterInfo`, `DeviceCapabilities`, `Instance`, `Adapter`, `Device`, `Queue`, `Surface` | `create_instance()`, `backend_name()`, `is_compiled_in()`, `vulkan_module_version()` |

Submodule wrapper semantics match the root functions they call. In particular,
`compute.readback_storage_buffer(buffer, out_data, size)` is `Buffer.download`
for a storage buffer, and `compute.dispatch` / `compute_barrier` /
`compute_to_graphics_barrier` forward to the encoder methods. `vulkan`
reports `"vulkan"` and `true`; `vulkan.create_instance()` creates a Vulkan
instance (equivalent to `Instance.create_with(BackendKind.Vulkan)`).

### Module versions

| Function | Value |
| --- | --- |
| `core_module_version()` | `1` |
| `vulkan_module_version()` | `1` |
| `buffer_module_version()` | `2` |
| `texture_module_version()` | `4` |
| `shader_module_version()` | `3` |
| `render_module_version()` | `6` |
| `surface_module_version()` | `3` |
| `math_module_version()` | `2` |
| `mesh_module_version()` | `2` |
| `material_module_version()` | `2` |
| `compute_module_version()` | `3` |

The private internal layer also carries an internal version; it is not a public
compatibility promise.

## Fixed limits and unsupported surface

| Area | Limit or status in `0.1.0` |
| --- | --- |
| Pipeline vertex bindings / attributes | 4 bindings, 8 attributes |
| Bind group layout | 8 descriptor bindings |
| Pipeline layout | 3 descriptor sets (create functions `_0`..`_3`) |
| Render passes per encoder | 8 including `PostProcess.apply` |
| Render graph | 32 resources, 32 passes, 8 reads and 8 explicit dependencies per pass, 320 transitions, 1024 edges |
| Deferred table | 64 parked resources, 16 pending transfers; flushes when full |
| Descriptor kinds | `StorageImage` is rejected with `Unsupported` |
| Samplers | Anisotropy is rejected with `Unsupported` |
| Present modes | FIFO works; `Immediate` and `Mailbox` are `Unsupported` |
| Compute | Compute pipelines, storage buffers, push constants, dispatch, coarse barriers, host download; no indirect dispatch, storage images, per-buffer barriers, or dedicated compute queues |
| Images | Base-mip upload/readback; mip generation for 8-bit color formats only; no non-base readback |
| Shaders | Precompiled SPIR-V only; entry point `main`; no in-library shader compiler |

See `docs/limitations.md` for the full list and `docs/guides.md` for usage
workflows.
