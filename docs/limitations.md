# Known Limitations and Unsupported Capabilities

This document is the consolidated list of what Nirqoba Graphics `0.1.0` does
not do, what was not verified, and what remains outstanding outside the
library. Nothing here should be read as a future compatibility promise; the
MVP scope is deliberately narrow. For positive coverage, see
`docs/validation.md`.

## Release and platform scope

- **Validated target:** Windows x64 with a Vulkan 1.x driver
  (`vulkan-1.dll`), on real hardware. Validation was performed on one machine
  with an Intel Iris Xe integrated GPU (vendor `0x8086`, device `0x46A8`,
  driver `32.0.101.7088`, Vulkan 1.4.3). No other GPU, operating system, or
  Vulkan driver was tested, and no software ICD run is claimed.
- **Linux and other platforms:** Linux (X11, XCB, Wayland), macOS, mobile, and
  other windowing systems are not implemented and not validated. The platform
  boundary (`internal/platform.nrqba`) keeps window-system code isolated and
  `docs/platform-support.md` lists what a Linux implementation would require,
  but nothing there is built or tested. Linux is documentation only in
  `0.1.0`.
- **Backends:** `Vulkan` is the only rendering backend. `Null` is a driverless
  instance that exposes zero adapters and rejects resource calls; it is useful
  for negative-path tests, not for graphics. `Test` is a deterministic
  CPU-side validation backend for library tests: it tracks handles and
  validates arguments and state, never executes GPU work, and is not a
  software renderer. It rejects surfaces, swapchains, pipeline-cache
  serialization, anisotropic samplers, and GPU timers with `Unsupported`.
- **Out of MVP scope:** editor, physics, advanced global illumination, ray
  tracing, mobile support, and validated cross-platform/BLAS/Apple/other-GPU
  support. None of these is present.

## Validation status

- **No Vulkan validation layers:** validation layers were not installed on the
  validation machine, so no validation-layer run has been performed or is
  claimed. Command recording, synchronization, and layout correctness are
  supported by explicit invalid-command tests and by pixel-exact or byte-exact
  readbacks on real hardware, not by layer output.
- **Barrier masks:** compute, compute-to-graphics, and internal transfer/pass
  barriers are verified only through result correctness and negative tests.
  Their `VkPipelineStageFlags`/`VkAccessFlags` choices have not been checked by
  validation layers.
- **Swapchain pixels:** swapchain images are not readable through the public
  API. Windowed output is validated by API state checks, successful
  presentation, and visual capture of the example window, not by pixel
  readback. Offscreen render targets are validated by pixel readback.
- **Test backend is not GPU coverage:** passing `tests/test_backend.nrqba`
  proves deterministic CPU-side validation and accounting only. Real GPU
  coverage is in the Vulkan-backed tests, stress tests, fixtures, and examples
  listed in `docs/validation.md`.
- **Shader tooling:** shaders must be precompiled SPIR-V. There is no GLSL or
  HLSL compiler in the library or the test pipeline. `tools/make_spirv.py` is
  a test-asset generator that assembles the committed fixtures; it is not a
  supported shader compiler. Only SPIR-V modules with a `main` entry point and
  the stages the library binds are accepted; other execution models report
  `Unsupported`.
- **No single-test filter in the harness:** the committed validation is run
  through the full `nirqoba test --no-warnings` suite. This is a tooling
  convenience limitation, not a library behavior.

## Feature and behavior gaps

### Device and memory

- Device feature enablement/selection is not implemented. Anisotropic
  filtering is always rejected with `Unsupported`; it is not silently ignored.
  The validated device's timestamp and timeline support is reported through
  `DeviceCapabilities`, but callers cannot request additional features or
  extensions beyond what the library enables for its own operation.
- Buffers and images are suballocated from per-memory-type pools. The default
  policy uses 8 MiB blocks, a 64 MiB maximum, and a 16 MiB dedicated threshold;
  callers can read or replace it through `Device.memory_policy()`,
  `Device.set_memory_policy()`, and inspect `Device.memory_stats()`. Policy
  changes apply only to blocks created afterwards. There is no eviction or
  memory-pressure callback mechanism, and `Device.trim_memory()` releases only
  empty pooled blocks (live and dedicated blocks are unaffected).
- On the validated Intel UMA adapter, every buffer kind selected memory type
  index 1, which is device-local, host-visible, and coherent. Therefore the
  direct host-access path was exercised, while the non-host-visible
  `Unsupported` branches and the synced staged path for device-local buffers
  were not exercised on hardware. Staged GPU transfers were exercised through
  images and `upload_async`. Do not assume all adapters behave like UMA.
- Deferred tracking holds at most 64 parked resources and 16 pending
  transfers; when full, the device flushes before parking. There is no
  configurable capacity.

### Images, samplers, and pixel utilities

- Image format support is queried from the driver. The new formats (`R8Unorm`,
  `Rg8Unorm`, `Rgba16Float`, `R32Float`, `R32Uint`) are validated by feature
  query and covered by creation and upload/readback round-trip tests on the
  validated adapter; sampling those formats through new shaders, mipmap
  generation, and pixel conversion remain limited to the formats described
  below. `FormatSupport` limits come from
  `vkGetPhysicalDeviceImageFormatProperties` for the default usage
  combination; other usage combinations and sample counts are not reported.
- `ImageDesc.usage` accepts explicit `GFX_IMAGE_USAGE_*` bits. Creation
  validates usage bits, class compatibility, and format features, and
  `Device.format_support` exposes the discovered features, but storage-image
  descriptor bindings are still unsupported in this release even when a
  storage-usage image can be created on a format that reports storage support.
- `Image.upload` and `Image.readback` cover the base mip level only and require
  the exact base-level byte size. No public API reads back a non-base mip
  level; tests probe upper levels with the explicit-LOD shader into a render
  target.
- `Image.generate_mipmaps` fills upper levels only for 8-bit RGBA8/BGRA8
  UNORM/sRGB images via linear blits (`vkCmdBlitImage`). Other formats report
  `Unsupported`. There is no custom mip generator.
- `texture_convert_pixels` converts channel order/alpha between 8-bit UNORM
  and sRGB formats on the CPU. It does not decode or encode sRGB, does not
  read `Rgba32Float` sources, and does not convert sRGB to `Rgba32Float`.
  Source and destination buffers must not overlap. There is no
  `Rgba32Float`/depth format conversion.
- Bind group image updates reject depth-format views (including combined
  depth/stencil views). Only color sampling is exposed; depth sampling and
  comparison samplers are not available.
- Combined depth/stencil formats (`Depth24UnormStencil8`,
  `Depth32FloatStencil8`) support attachment, transfers, and aspect views, but
  there is no stencil state or stencil test in pipelines, no stencil upload or
  readback path (image upload/readback and `RenderTarget.read_depth` copy the
  depth aspect only; combined-format readback byte layout is
  implementation-defined), and no sampled/blit support is claimed beyond what
  `Device.format_support` reports. Hardware support for these formats is
  device-dependent and not guaranteed; the validated Intel adapter was used for
  the feature-gated checks only. Aspect-subset views (`Depth`/`Stencil` on
  combined images, `Depth` on `Depth32Float`) are for transfers, readback, and
  inspection; render-pass depth attachments require the full-aspect view.
- `DescriptorKind.StorageImage` exists in the public enum but is rejected with
  `Unsupported`; storage images are not implemented.
- Sampler addressing supports `Repeat`, `MirroredRepeat`, `ClampToEdge`, and
  `ClampToBorder` as descriptor values, but no border-color customization API
  is exposed. Anisotropy is unsupported.

### Shaders, pipelines, and binding

- Shaders are precompiled SPIR-V with entry point `main`; there is no runtime
  compilation, reflection, specialization constants, or shader include
  system. `Shader.word_count()` is the only introspection beyond stage.
- The library does not inspect shader push-constant usage. The pipeline layout
  push-constant size must be at least every static range used by shaders bound
  to it. An undersized layout is not reliably rejected and corrupted Intel
  driver memory in testing (crash at process exit); always size the layout to
  cover the shader.
- Fixed pipeline limits: 4 vertex bindings and 8 vertex attributes per
  `PipelineDesc`; 8 attributes per `VertexLayoutDesc`; add helpers silently
  ignore entries past capacity.
- Fixed layout limits: 8 descriptor bindings per bind group layout and 3
  descriptor sets per pipeline layout (`create_pipeline_layout_1..3`).
- Pipeline specializations: no tessellation, geometry, mesh, task, or
  ray-tracing stages; no dynamic rendering; no per-pipeline blend state,
  depth-bias state, stencil state, multisampling state, or viewport/scissor as
  pipeline state. Blending is off; alpha blending is not available.
- `Pipeline.uses_depth()` comes from `PipelineDesc.depth_test`, and a pipeline
  may only be bound in a pass whose `use_depth` and depth attachment format
  match. Depth behavior is limited to the `depth_test`, `depth_write`, and
  `depth_format` fields in `PipelineDesc` (`depth_write = true` with
  `depth_test = false` is rejected as an invalid description; depth compare is
  always less-or-equal); there is no stencil test or depth-bias state.
- Pipeline caches are opaque blobs and are validated against driver/device
  data. The test backend rejects cache save/load with `Unsupported`. On the
  validated Intel driver, a reused non-empty pipeline cache made compute
  pipeline creation slower per call (50-120 microseconds versus about 2
  microseconds with a fresh cache), so the compute path uses a transient
  cache per call while graphics creation reuses an internal cache. This is
  hardware/driver-specific behavior.

### Rendering and presentation

- Fixed encoder limit: 8 render passes per command encoder, including passes
  recorded by `PostProcess.apply`. An encoder has one command buffer; there is
  no multi-threaded command recording, secondary command buffers, or render
  bundles.
- Frame passes support one color attachment and an optional depth attachment.
  There is no multi-target frame pass, no MSAA, and no per-frame dynamic
  rendering.
- Presentation is FIFO only. `PresentMode.Immediate` and
  `PresentMode.Mailbox` are rejected with `Unsupported` at swapchain creation
  because the shared `vulkan.Swapchain` wrapper exposes neither present-mode
  selection nor old-swapchain handoff. Swapchain images are color attachments
  only, and there is no readback from them.
- Swapchain recreation calls `vkDeviceWaitIdle` and rebuilds the native
  swapchain and synchronization objects. It is simple and safe but is not a
  low-latency resize path. Frames and encoders live across `recreate` become
  stale and must be discarded.
- Surface extent handling prefers the surface's current extent when defined
  (on Win32 the client area), clamped to capabilities, so the swapchain extent
  follows the client area rather than the requested window size.
- State synchronization for user-controlled resources is coarse: the encoder
  exposes compute and compute-to-graphics barriers at the appropriate points,
  and the library manages image layouts internally, but there are no per-buffer
  barriers, events, or fine-grained subresource tracking. Applications cannot
  express aliasing barriers or custom memory dependencies.
- `set_viewport`/`set_scissor` exist on the encoder, but there is no scissor
  test toggle or depth-bias control beyond default pipeline state. The default
  viewport and scissor cover the pass attachments.

### Render graph

- `RenderGraph` is a planner only: it computes execution order, dependencies,
  and an image-layout transition plan, but it inserts no barriers, records no
  commands, and allocates no transient or aliased resources. Applications must
  record passes and barriers themselves through `CommandEncoder`.
- Fixed graph limits: 32 resources, 32 passes, 8 reads and 8 explicit
  dependencies per pass, 320 planned transitions, and 1024 edges. Exceeding
  them fails declaration or compilation with an error rather than growing.

### 2D, materials, and post-processing

- 2D support consists of the shared quad mesh (`create_quad_mesh`), clip-space
  transform/tint helpers (`quad_2d_matrix`, `sprite_write_push_constants`),
  and the sprite shader pair. There is no sprite batching, texture atlas, text
  renderer, or alpha blending. The quad helper and sprite shaders are a
  starting workflow, not a 2D engine.
- The built-in material shader uses one fixed light at +Z with ambient 0.25
  plus 0.75 Lambert and additive emissive; metallic and roughness are passed
  to custom shaders only. Each material owns its layout and texture, so
  pipelines are created per material; there is no material batching or
  instanced material path.
- Post-processing supports a single full-screen-triangle pass into a
  color-only target with the caller's fragment shader and one set-0 descriptor
  set. There is no built-in effect chain, ping-pong helper, clearing by
  `apply`, or blending. The target must be color-only and share the
  post-process color format.

### Compute

- Implemented: compute pipelines (including cached creation), storage-buffer
  bind groups, push constants, dispatch, `compute_barrier`,
  `compute_to_graphics_barrier`, and host readback through `Buffer.download`
  or `compute.readback_storage_buffer`.
- Not implemented: indirect dispatch, storage images, per-buffer barriers,
  dedicated compute queue selection (the compute queue view prefers a
  compute-capable family with graphics fallback; all queue families were 0 on
  the validated adapter), async compute overlap, and validation-layer proof of
  barrier masks. Dispatch recording is on one encoder/queue at a time.

### Statistics and timing

- `RenderStats` reports what the encoder recorded, not GPU execution counters.
- `GpuTimer.read()` is a non-blocking poll. It cannot verify encoder
  completion by itself; it reports results only after the recorded submission
  has completed (for example through `submit_and_wait` or `Device.wait_idle`).
  There is no blocking read, no multi-sample ring, and one recorded pair yields
  one sample. The test backend reports GPU timers as `Unsupported`.
- Timing notes from the validated machine (see `docs/validation.md`):
  synchronous GPU submissions with real work cost roughly 250 microseconds of
  wall time due to GPU/driver wake-up latency, while an empty
  `submit_and_wait` costs about 1 microsecond and CPU recording is a small
  fraction of frame cost. These are observations on one machine, not
  guarantees.

## Unresolved compiler requirements

- **Dotted package submodule imports:** the package layout requires a Nirqoba
  compiler with dotted package submodule import resolution and lazy
  package-graph mappings. This was implemented in the core repository as
  `feat(imports): resolve dotted package submodule imports` (commit
  `895781af`). Older compilers cannot load `nirqoba_graphics.*` submodules; the
  library does not work around this.
- **Stale reads in very large functions:** on the compiler version used for
  validation, repeated direct calls on the same receiver inside a very large
  function (for example `device.resource_stats()` or `enc.is_valid()` after a
  mutation) could return stale pre-mutation values. The same calls through
  small helper functions taking `borrow ptr` handles returned fresh values, and
  small standalone probes were unaffected. The stress tests use helper
  functions as a workaround. This is an open compiler issue, not library
  behavior, and it is recorded in `docs/validation.md`.
- **Language quirks that shape usage:** unsuffixed float literals are doubles
  and need ` as float`; `memory.allocate<T>(size)` takes bytes; `let` bindings
  cannot be passed to `borrow mut ptr` parameters; a `borrow ptr` parameter
  cannot have its address taken or be cast with `as ptr`. These are documented
  for users in `docs/guides.md` because the public API's pointer and borrow
  signatures expose them.

## Release status

`0.1.0` is a local release candidate on Windows x64 with real-hardware Vulkan
validation. The repository stays on local `main` and has not been pushed or
published by this work. Vulkan validation layers have not been run, Linux is
not implemented, and the only validated graphics adapter is the Intel Iris Xe
listed in `docs/validation.md`. Treat any capability not covered there or in
this document as unverified, not as implemented.
