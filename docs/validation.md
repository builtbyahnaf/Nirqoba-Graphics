# Validation

## Current scope

Phase 2 validation covers package resolution and public module independence
(Phase 1) plus real Vulkan instance creation, adapter enumeration and
selection, device and queue creation, capability discovery, Win32 surface
creation, deterministic teardown, and structured error/rollback paths.

Phase 3 validation adds real GPU buffer allocation, mapping, and transfers;
image and depth-format allocation with base-mip upload/readback; image views;
samplers; fence-tracked deferred destruction (including scope `Drop` and
device teardown draining); resource statistics; and the full resource error
contract.

Phase 4 validation adds SPIR-V shader loading and validation, descriptor set
layouts and bind groups, pipeline layouts with push constants, graphics
pipeline creation with pass-through validation and pipeline caches, and
command recording: offscreen render passes (color and color+depth), vertex and
index buffer binding, viewport/scissor, non-indexed and indexed draws, uniform
bind groups, push constants, combined image samplers, and synchronization,
verified by pixel and depth readback on real Vulkan hardware.

Phase 5 validation adds real window presentation: swapchain creation and
property reporting, clear-and-present frames cycling through in-flight slots,
encoder-less and multiple simultaneous acquired frames, implicit presentation
on frame destroy/drop, frame and encoder error paths, stale frames across
recreation, resize/minimize/restore handling, a textured depth-tested indexed
cube rendered into swapchain images through the public 3D workflow, texture
upload and bind validation, destroyed-swapchain behavior, and ordered
shutdown. Window pixels were additionally checked manually with a Win32
`PrintWindow` capture of the running example; swapchain images themselves are
color-attachment-only and cannot be read back through the public API.

Phase 6 validation adds CPU-side camera, quaternion, transform, and
orthographic projection math; offscreen render targets with color and
optional depth images, color and depth readback, sampling a target into
another target, and depth-tested target passes; a deterministic CPU-only
render graph planner (dependency derivation, ordering, transition planning,
limits, error paths); vertex-layout helpers and packing; mesh and material
abstractions with validation, rollback, and resource statistics; and an
end-to-end scene integration that compiles a multi-pass graph, executes the
passes in the compiled order on real Vulkan hardware, shares one mesh across
a material pipeline and a sprite pipeline, and composites one target into
another.

Phase 7 validation adds compute pipeline creation, descriptor setup, dispatch,
synchronization, and readback on real Vulkan hardware: compute-stage shader
loading, storage-buffer bind groups and pipeline layouts with compute
push-constant ranges, storage buffer allocation helpers, plain and cached
compute pipelines, the compute submodule wrappers, cross-stage and stale-handle
rejection, compute recording outside render passes, dispatch and barrier
validation errors, compute-to-compute and compute-to-graphics barrier ordering,
storage-buffer readback of dispatch results, and fragment-shader reads of
compute output. Barrier ordering is validated by observed results on this
adapter; no Vulkan validation layers are installed, so the barrier access/stage
masks are not layer-verified.

Phase 7 validation also covers the texture and post-processing foundations:
CPU pixel conversion tables and error paths, GPU mipmap generation verified
with explicit-LOD fragment probes, full-screen post-process composite,
per-encoder render statistics, GPU timestamp timers, destroyed-handle behavior,
and resource statistics.

Phase 7 reuse validation covers resource and pipeline reuse behind the public
API: repeated uncached and caller-cached graphics/compute pipeline creation, a
destroyed cache rejecting both pipeline families, render-pass cache hits with
changing clear values and depth values across RGBA8/BGRA8 UNORM/sRGB targets,
cache overflow falling back to encoder-owned render passes (LOAD-preserved
color and depth-clear readback), fence-pool overflow with twelve in-flight
submissions and reuse by a following round, destruction of a submitted
encoder, and resource-stat baseline restoration after teardown.

Phase 7 performance coverage adds `tests/benchmark_workloads.nrqba`, a
committed reproducible workload that times pipeline creation, recording,
submission, compute dispatch, and transfers and checks its rendered and
computed results; baseline numbers and their interpretation are recorded
under Performance notes below.

Phase 8 begins with the platform backend boundary: the Win32 surface binding
was moved behind the private `internal/platform.nrqba` module, extension-name
and surface-creation calls go through its helpers, and the surface lifecycle
test (`tests/lifecycle_surface.nrqba`) plus the rest of the suite were rerun
on real Windows x64 hardware through that boundary. Offscreen rendering and
compute do not touch the platform module. The platform code audit and the
requirements for an unvalidated Linux (X11/XCB/Wayland) implementation are in
`docs/platform-support.md`; no Linux code is built or claimed.

Phase 8 also adds the deterministic `BackendKind.Test` backend and its
validation suite, `tests/test_backend.nrqba`. The test backend is CPU-side
argument validation, state tracking, and statistics only: it allocates ordinary
host memory for buffers and images, completes submissions immediately, never
executes GPU work, and never loads a Vulkan driver. Passing tests against it
therefore prove the public API's validation order, error kinds, lifetime rules,
and accounting, and must not be read as evidence of real GPU execution or
driver behavior; real hardware coverage remains in the Vulkan-backed suites.

The `0.2.1-beta` memory architecture work adds `tests/resources_memory_pool.nrqba`:
default policy and validation of `set_memory_policy`, pool suballocation and
block accounting, retention/reuse/trim behaviour, dedicated allocations and
their immediate release, fragmentation statistics, budget rejection with
empty-block reclamation and page-sized tight fallback, persistent mapping of
pooled host-visible buffers with byte-exact round trips, and the test backend's
no-pool contract. The same test runs the Vulkan path on the validated adapter
and the deterministic test-backend path in one program. `tests/resources_formats.nrqba`
covers the additional formats, `Device.format_support` discovery, and explicit
image usage validation on both paths.

Shader test assets are committed SPIR-V binaries under `tests/shaders/`
assembled by the committed Python helper `tools/make_spirv.py`; no `glslc` or
`spirv-val` is required or available on the validation machine.

Validated toolchain and machine:

- Nirqoba development compiler built from `Project Nirqoba` at commit
  `895781af` (dotted package submodule import support).
- Windows x64.
- Vulkan 1.4.3 ICD on Intel(R) Iris(R) Xe Graphics (integrated GPU,
  vendor ID `0x8086`, device ID `0x46A8`, driver version `1661872`,
  1 memory heap totalling 8,445,489,152 bytes).
- Validation layers: not installed on this machine, so validation-layer runs
  are not claimed. The library creates instances with no layers enabled;
  validation-layer runs remain a known limitation for `0.1.0` (see
  `docs/limitations.md`).

## Commands

```powershell
powershell -File scripts/setup-dev-deps.ps1 -CoreRoot "D:\Actual Project Files\Project Nirqoba"
& "D:\Actual Project Files\Project Nirqoba\build\msvc-dev\bin\nirqoba.exe" test --no-warnings
```

The suite is `tests/*.nrqba`; each program prints deterministic check results
and exits non-zero when a check fails.

## What the tests prove

Phase 1 (`imports_*.nrqba`):

- `import nirqoba_graphics as gfx;` resolves the root library entry.
- `import nirqoba_graphics.render as ngr;`, `.vulkan`, `.compute`, and other
  submodules resolve only the named submodule and its transitive root import.
- Root and submodule types are identical (`gfx.GraphicsError` and
  `ncore.GraphicsError` unify in function signatures).
- Package-level helpers are pure: version, backend description, capability
  defaults, and error naming do not touch the OS or GPU.
- Unimported sibling submodules are never parsed or loaded (compiler-level
  fixture `dotted_package_imports` in the core repository).

Phase 2 (`lifecycle_*.nrqba`):

- `Instance.create()` loads the Vulkan loader lazily, creates a Vulkan
  instance, and enumerates physical adapters; `adapter_info()` reports a
  non-empty device name, vendor ID, graphics capability, heap count, and
  memory size.
- `request_adapter()` / `select_adapter()` return valid adapters; an
  out-of-range index fails with `InvalidArgument`; `destroy()` is idempotent.
- `BackendKind.Null` creates a valid driver-free instance with zero adapters;
  adapter requests fail with `AdapterUnavailable` and surface creation fails
  with `Unsupported`.
- `Device` creation succeeds through the public API; `info()` and
  `capabilities()` agree; on the validated Intel adapter the device reports
  API 1.4, push-constant limit 256, 2D image limit 16384, 8 color attachments,
  and compute, sampled-image, depth, swapchain, and timeline-semaphore support.
- Graphics, compute, and transfer queue handles are valid with kind and
  family-index reporting (`0` for all three on the validated adapter).
- `wait_idle()` succeeds on a live device and fails with `InvalidState` after
  `destroy()`.
- `Instance.create_surface` creates a real surface from a hidden `win32`
  window; a null native handle fails with `InvalidArgument`; surface and
  handle destruction are idempotent and safe to repeat.
- Invalid parent handles (`Null` adapter -> device, invalid device -> queue)
  report structured errors without calling into the backend.
- Eight repeated nested scope cycles (instance -> adapter -> device -> queue
  released automatically by `Drop`) and two explicit device
  create/destroy cycles (including clamped queue priorities) complete without
  crashes or heap errors.

Phase 3 (`resources_*.nrqba`):

- `resources_memory_pool.nrqba`: `memory_policy()`/`set_memory_policy()`
  defaults and `InvalidArgument` validation; four 64 KiB buffers share one
  2 MiB block with expected committed/live/free/reuse statistics and unchanged
  `ResourceStats`; freed blocks are retained, reused, and released by
  `trim_memory()`; dedicated blocks hold one allocation and are freed
  immediately; non-adjacent frees report 500 permille fragmentation; a request
  over the policy budget fails with `OutOfMemory` and increments
  `budget_rejections`, empty blocks are reclaimed to admit a later request, and
  a pooled request falls back to a page-aligned tight block; pooled
  host-visible buffers map/write/read byte-exact while sharing one block; the
  test backend reports defaults, zeroed stats, and `Unsupported` for policy
  changes.
- `resources_readback.nrqba`: `readback_buffer_desc` / `create_readback_buffer`
  create a host-visible `Readback` buffer with the expected kind, size, and
  `ResourceStats` counts; mapped write/read and upload/download round-trip
  byte-exact; destroyed handles report `InvalidState`; zero size is rejected
  with `InvalidArgument` without changing live counts; the test backend
  supports the kind with ordinary host memory.
- `resources_formats.nrqba`: `image_format_bytes_per_pixel` for every format
  (including the combined depth/stencil formats) and unknown enum values;
  `image_format_is_depth`/`image_format_has_stencil`; the test backend's
  deterministic `FormatSupport` table (features, depth and stencil flags,
  bytes per pixel, 16384 extent, 15 mip levels) and zeroed results for unknown
  formats; test backend creation, default usage reporting, and upload/readback
  for the new formats plus `Depth32Float` and the two combined formats; usage
  validation (`InvalidArgument` for unknown bits, color/depth class mismatch,
  unknown format; `Unsupported` for storage on formats without the feature)
  with live image counts unchanged; explicit storage and sampled/transfer
  usage; on the real Vulkan backend, discovery for all formats,
  creation/usage/upload/readback round-trip for the new color formats,
  feature-gated storage and color-attachment outcomes matching
  `format_support`, and invalid-device empty support and `InvalidState`.
- `resources_depth_stencil.nrqba`: test-backend combined-format discovery
  (depth, stencil, attachment, transfers, no storage/color attachment, no
  linear filter, 4 bytes per pixel), upload/readback byte equality, usage
  rejections (color attachment/storage/unknown bits; depth attachment on a
  color format), aspect-view matrix (default `DepthStencil`; `Depth`/`Stencil`/
  `DepthStencil` valid; `Color` and out-of-range aspects `InvalidArgument`;
  destroyed image `InvalidState`; `Depth32Float` accepts only `Depth`; color
  formats accept only `Color`), render target with combined depth (depth
  upload/readback size validation, invalid depth format rejection), pipeline
  depth-format validation/reporting, and encoder pass/bind compatibility
  (aspect-subset depth views rejected as attachments, mismatched pipeline
  depth format rejected, depth pipelines rejected in color-only passes).
  On the real Vulkan backend the combined formats are probed and, when
  `depth_stencil_attachment` is reported, created with explicit attachment/
  transfer usage, uploaded/readback (transfer success only; packed layout not
  asserted), given full and aspect views, and used as a render target depth
  attachment for a clear-only pass with color clear readback and depth readback
  size validation; a `Depth24UnormStencil8` target is drawn with a matching
  depth-tested pipeline while a `Depth32Float` pipeline is rejected at bind.
  Combined-format hardware outcomes are feature-gated; the Null backend
  reports no combined support. The test backend is deterministic CPU-side
  validation only, not GPU evidence; no Vulkan validation-layer run was
  performed.
- `resources_buffer.nrqba`: every buffer kind allocates on the real device;
  size, alignment, memory type, and host-visible/device-local flags report
  the driver's actual memory properties; mapping, writing, reading, upload and
  download round-trip byte-exact patterns; idempotent mapping, re-mapping
  after unmap, and teardown behave; allocation counts and byte stats match.
- `resources_image_sampler.nrqba`: RGBA8 4x4 mip-3 and Depth32Float and
  RGBA32Float images create, upload, and read back byte-exact; views report
  matching dimensions and format; invalid descriptors (zero/negative/too many
  mips, beyond `max_image_dimension_2d`) are rejected with the right
  `ErrorKind` and leave accounting unchanged; sampler defaults and custom
  descriptors are stored; anisotropic requests report `Unsupported`; scope
  cleanup releases views before images.
- `resources_deferred.nrqba`: `upload_async` on device-local-requested buffers
  is fence-tracked; destroying a buffer while pending invalidates the handle
  and parks its bytes (`deferred_bytes`, `deferred_resource_count`); after
  `wait_idle`, a non-blocking `process_deferred()` reaps the pending work and
  releases the parked objects; `flush_deferred()` waits and releases several
  parked resources; explicitly host-visible async uploads complete without
  deferred work; scope `Drop` parks pending buffers; device teardown drains
  pending and deferred work and post-teardown queries report zeroed stats and
  `InvalidState` errors.
- `resources_errors.nrqba`: null devices reject resource creation with
  `InvalidState` and zeroed stats; zero-size buffers and invalid image
  descriptors report `InvalidArgument`; unmapped write/read report
  `InvalidState`; zero-size, null-data, and out-of-range accesses report
  `InvalidArgument`; a successful write resets the stored error; upload size
  and null checks; destroyed buffers/images report `InvalidState` on every
  operation and `create_view` from a destroyed image yields an invalid view;
  device teardown invalidates subsequent creations and deferred calls.

Phase 4 (`pipeline_*.nrqba`, `commands_draw.nrqba`):

- `pipeline_shader.nrqba`: SPIR-V files load from disk with the requested
  stage and expected word counts; loading from memory matches file loading; a
  missing file and truncated or malformed SPIR-V report `ShaderLoadFailed`; a
  stage/execution-model mismatch reports `InvalidArgument`; an unsupported
  execution model reports `Unsupported`; handles are invalid after failed
  loads and destroyed handles reject later calls with `InvalidState`.
- `pipeline_bindings.nrqba`: bind group layouts accept valid descriptor
  bindings and reject duplicate/invalid bindings with `InvalidArgument`;
  pipeline layouts with 0–3 sets report set and push-constant sizes; bind
  groups report set index and `is_complete()`; buffer and image/sampler
  updates validate set index, binding index, descriptor kind, resource
  validity, and buffer range; stale layout serials and cross-layout updates
  are rejected.
- `pipeline_create.nrqba`: graphics pipelines build from vertex/fragment
  shaders, vertex layout helpers, topology, cull, and depth state for every
  color format; `Pipeline` reports color format, depth usage, topology, and
  cached-creation status; invalid descriptors (bad topology/cull/front-face,
  depth state with a depth color format or mismatched depth write, duplicate
  bindings/locations, out-of-range binding or attribute counts, zero stride,
  wrong shader stage, dead layout/shader/cache) report the expected
  `InvalidArgument`/`InvalidState`; `PipelineCache` saves, reloads, and
  reports size; uncached, cached, and cache-reloaded creation all succeed.
- `commands_draw.nrqba`: an encoder is created unsubmitted; out-of-order and
  in-pass ordering violations report `InvalidState`/`InvalidArgument`; a
  clear-only pass produces the expected RGBA8 values; scissor and viewport
  confine draws to the expected pixels and reject invalid rectangles; a
  fullscreen triangle vertex-buffer draw produces green, load-op plus blue
  draws with `first_vertex` and scissors preserve/overwrite the right regions,
  and vertex-buffer offsets select the intended vertices; validation covers
  missing/out-of-range bindings, zero counts, instancing, and unused bindings;
  indexed draws cover `Uint16` with offsets, `first_index`, `vertex_offset`,
  and `Uint32` offsets, plus index-binding validation, zero-index draws,
  overflow rejection, and recovery; uniform bind groups work when bound before
  or after the pipeline and reject mismatched layouts/sets, missing bindings,
  and dead resources; push constants work as one full push and as split
  pushes at an offset, with alignment/size/range errors; a 4x4 texture uploads
  and samples through a combined image sampler to exact colors; depth passes
  clear and test depth with `LESS_OR_EQUAL` (viewport depth remap fails a
  depth-tested draw against a nearer clear, the default viewport passes and
  writes depth 0) and reject mismatched depth formats/dimensions, depth
  pipeline state mismatches, and destroyed attachments; multiple passes write
  two targets; the ninth pass in one encoder reports `Unsupported`; destroying
  an encoder after `submit()` without `wait()` blocks until completion and
  releases safely; device teardown with submitted, ended, and open encoders is
  safe, encoders reject calls afterwards with `InvalidState`, and cleanup
  destroys handles after device teardown without touching the dead device.

Phase 5 (`rendering_lifecycle.nrqba`):

- Swapchain descriptions: defaults (FIFO, two frames in flight) and rejection
  of Immediate/Mailbox (`Unsupported`), zero and excessive frame counts
  (`InvalidArgument`), and negative extents (`InvalidArgument`); rejected
  swapchains report `InvalidState` for later `recreate`/`acquire_frame`.
- Valid swapchain creation reports client extent within the requested window
  size, adapter image count (3 on the validated adapter), configured frame
  count, FIFO mode, format, and non-minimized state.
- Six clear-and-present frames record and present through the frame-attached
  render pass, cycling through swapchain image indices; frames are acquired
  and presented without an encoder (empty submission) and two frames are held
  concurrently before either is presented.
- Acquired frames present implicitly through `Frame.destroy()` and through
  scope `Drop`; double destroy and double present are safe/rejected; presenting
  before the bound encoder submits returns `InvalidState` and leaves the frame
  usable for the later submit and present; a second encoder cannot take over a
  frame; depth-description mismatches return `InvalidArgument`.
- Across `Swapchain.recreate` (same size, resize to 320x240, restore to
  200x150), a held frame and an ended-but-unsubmitted encoder become stale:
  the frame reports `is_valid() == false`, `frame.present()` and `enc.submit()`
  return `InvalidState`, `frame.destroy()` does not present, and the swapchain
  keeps rendering and presenting.
- Window minimization: the swapchain reports minimized, zero images and zero
  extent, `is_valid() == false`, `acquire_frame()` returns
  `SwapchainOutOfDate`, and `recreate()` while minimized stays minimized;
  restoring produces a valid swapchain at the original extent.
- Full 3D workflow: SPIR-V mesh shaders under `tests/shaders/` load, a
  combined-image-sampler bind group and 128-byte push-constant pipeline layout
  bind, a 32-byte vertex layout (position/UV/normal) declares, and
  `Device.create_texture` uploads a 64x64 RGBA8 checker texture that renders
  through `Texture.bind` into a private-depth frame pass. Bind order, depth
  format/extent checks, and depth pipeline misuse are rejected. Cube frames
  render at the base extent, after resize + recreate + depth rebuild, and after
  restore + recreate + depth rebuild.
- Texture validation: re-upload succeeds; wrong byte counts and invalid
  descriptors (zero width, short data, two mip levels) return `InvalidArgument`
  with rollback; binding onto a uniform-buffer or unknown binding returns
  `InvalidArgument`; destroyed textures reject upload/bind with `InvalidState`.
- Destroyed-swapchain acquire/frame paths report `InvalidState`, and ordered
  explicit shutdown completes with `device.wait_idle()`.
- `examples/rotating_cube` was built and run for five frames (exit 0) and its
  window was captured manually to confirm a shaded, textured, depth-tested
  cube with the expected clear color.

Phase 6 (`math_camera.nrqba`, `render_target.nrqba`,
`render_graph.nrqba`, `mesh_material.nrqba`, `scene_render.nrqba`):

- `math_camera` (49 checks, CPU-only, no GPU or window): quaternion identity,
  axis-angle rotation, composition matching matrix composition, conjugation,
  and normalization; transform TRS composition, point and direction
  transforms, and parent/child composition; `mat4_ortho_vk` Y-down NDC with
  depth in `[0, 1]`; perspective and orthographic cameras via
  `camera_view`/`camera_projection`/`camera_view_projection`;
  `camera_is_valid` rejecting degenerate configurations; and the
  `nirqoba_graphics.math` re-exports.
- `render_target` (157 checks): descriptor defaults and helpers, validation
  and rollback on invalid extent, formats, and sampler, creation with and
  without depth, clear, color and depth readback, depth-tested
  target draws, sampling a target's color into another target through a
  custom bind group, `bind_color_texture` validation, destroyed and
  dead-device handle behavior, and teardown with resource statistics restored.
- `render_graph` (339 checks, CPU-only): descriptor helpers and defaults,
  resource and pass declaration validation, fixed capacity limits, WAW, WAR,
  and RAW dependency derivation, read-before-write hazards and cycles,
  explicit forward dependencies and collapsing of duplicates, Texture
  resources as external inputs, depth and color transition ordering, layout
  round-trips and absence of same-layout transitions, deterministic ordering,
  invalidation after edits, and recompilation.
- `mesh_material` (199 checks): vertex layout helpers and presets, pipeline
  layout application, parameter and matrix packing, mesh and material
  validation, rollback, and destruction, material parameter and albedo
  updates between draws, pipeline creation with shader-stage checks, offscreen
  scene rendering with lit, textured, emissive, indexed, instanced, and
  sprite draws, draw-through-material restrictions, cross-material binding
  rejection, destroyed-handle behavior, and resource statistics.
- `scene_render` (80 checks): a compiled five-resource, three-pass plan is
  executed on hardware in the planner's order across three render targets with
  the planned transition sequence; one indexed mesh is shared by a
  depth-tested material pipeline and a sprite pipeline; material parameter
  changes are applied through the existing pipeline and bind group; the first
  target is composited into a third via a fullscreen texture pipeline; pixel
  readbacks, planner accessors, dead-plan behavior, and resource statistics
  are asserted.

Phase 7 (`compute_pipeline.nrqba`, `compute_dispatch.nrqba`):

- `compute_pipeline` (117 checks): `compute_fill.spv` loads as a compute-stage
  shader; storage-buffer descriptions and `create_storage_buffer` produce
  host-visible `Storage` buffers; a storage-buffer bind group layout at the
  compute stage builds a one-set pipeline layout with a four-byte push-constant
  range; binding the storage buffer marks the group complete while a wrong
  buffer kind or unknown binding is rejected as `InvalidArgument`; plain and
  cached compute pipelines are valid, report `is_compute()`, and leave
  resource statistics unchanged; compute and graphics pipelines reject shaders
  from the wrong stage in both directions; destroyed shader, layout, and cache
  handles fail as `InvalidState`; every compute-submodule v3 wrapper creates
  valid handles (version check updated to 3); destroying all handles restores
  live resource counters while cumulative allocation counters stay monotonic;
  and post-device-teardown creation reports `InvalidState` on returned
  handles.
- `compute_dispatch` (113 checks): `compute_fill.spv`, `compute_double.spv`,
  and `storage.frag.spv` load in the expected stages; compute pipeline
  layouts with compute-visible and fragment-visible storage-buffer bindings
  and a four-byte push-constant range are created; a fresh encoder rejects
  dispatch before a pipeline is bound, accepts barriers, rejects graphics
  binding, pre-pipeline bind groups, and pre-pipeline push constants outside a
  pass, allows a compute pipeline to bind before its group, rejects dispatch
  with a missing set, rejects misaligned, oversized, or zero-byte push
  constants, rejects cross-layout bind groups and out-of-range set indices,
  rejects zero group counts on every axis, and rejects dispatch, compute
  pipeline binding, and both barriers inside a render pass and on a completed
  encoder. On hardware, one encoder records a fill dispatch (addend 0.125)
  over 16 floats, a compute barrier, a doubling dispatch, a
  compute-to-graphics barrier, and a render pass whose fragment shader reads
  storage element 0 into a 4x4 color target; readback verifies all 16 storage
  values equal `(i + 0.125) * 2.0` and all 16 pixels carry red in 63..64 with
  green 0, blue 0, alpha 255. A second encoder exercises the compute
  submodule v3 wrappers (`dispatch`, both barriers, and
  `readback_storage_buffer`) with addend 0.5, verifies values
  `i + 0.5`, checks a missing-pipeline wrapper dispatch reports
  `InvalidState`, and checks zero-size wrapper readback reports
  `InvalidArgument`. Stale handle checks, resource statistics returning to the
  baseline with monotonic cumulative counters, and late-encoder compute calls
  reporting `InvalidState` after device teardown are also asserted.

Phase 7 (`texture_utilities.nrqba`):

- `texture_utilities` (229 checks): module versions for `texture` (4) and
  `render` (6); `DeviceCapabilities` timestamp fields (`supports_timestamps`,
  positive `timestamp_period_ns`) and their agreement with `Device.info()`;
  zeroed `empty_render_stats`/`empty_gpu_timing` and submodule snapshots; CPU
  conversions for RGBA8 UNORM↔BGRA8 UNORM (including the submodule wrapper),
  same-format copy, Rgba8Srgb↔Bgra8Srgb swap, same-family sRGB↔UNORM byte
  copies, RGBA8/BGRA8 UNORM to `Rgba32Float` expansion (`byte / 255`),
  same-format `Rgba32Float` copy, and `Unsupported`/`InvalidArgument` paths
  (sRGB to float, float source, depth formats, unknown enums, null pointers,
  zero and negative dimensions). On hardware a 4x4 mip-3 half-red/half-blue
  image rejects `generate_mipmaps` on a single-level image (`InvalidArgument`)
  and on `Rgba32Float` (`Unsupported`), generates its chain, keeps the base
  level unchanged on readback, and is sampled by an explicit-LOD fragment
  shader (`explicit_lod.frag.spv`): LOD 1 renders left red / right blue into an
  8x8 target and LOD 2 renders uniform purple (r and b in 120..135, g ≤ 8,
  a ≥ 250). `create_post_process` rejects a vertex shader as the fragment
  stage, a layout without a set, `Rgba32Float` and `Depth32Float` color
  formats (`InvalidArgument`), and a destroyed shader (`InvalidState`);
  `apply` rejects a depth target, a mismatched color format, a foreign bind
  group (`InvalidArgument`), an incomplete bind group, an active render pass,
  and a non-recording encoder (`InvalidState`); the successful composite
  records one render pass, one draw, one pipeline binding, and one descriptor
  binding (exact stats tuple) and the target readback matches the half pattern.
  Render statistics are asserted as exact ten-field tuples after each
  successful call for a two-pass graphics encoder (bind-before-pipeline group
  not counted until a pipeline is bound, bindings re-counted on
  `bind_pipeline`, rebinding, indexed and plain draws, index buffer binding,
  failed commands leaving counters unchanged, stability after submission), a
  fresh encoder, and a compute encoder (pipeline, descriptor, push, two
  dispatches, both barriers). GPU timer checks cover unavailable reads with no
  pair, rejection of start/end inside a render pass, end without start, a
  second open timer, a different timer on end (`InvalidState`), an unavailable
  read before submission, rejection on a completed encoder, available
  `end_ticks >= start_ticks` and non-negative `elapsed_ms` after
  `submit_and_wait` for two independent timers, and `InvalidState` after
  destroy. Teardown restores live/allocated/deferred counters with cumulative
  counters monotonic. Mipmap levels 1 and 2 are only observable through the
  explicit-LOD probe because `Image.readback` reads the base level only.

Phase 8 (`test_backend.nrqba`, 434 checks, CPU-only through
`BackendKind.Test`, plus the driverless `BackendKind.Null`):

- Backend metadata: `backend_info` titles, availability flags, and priorities
  for `Auto`, `Vulkan`, `Test`, and `Null`; `resolve_backend` leaves explicit
  kinds unchanged and resolves `Auto` to `Vulkan`.
- Instance and adapter: a `Test` instance is valid with one synthetic adapter
  named "Nirqoba Test Backend", zeroed vendor/device/API/driver/heap/memory
  fields, and graphics/compute/transfer queue flags; `select_adapter` rejects
  out-of-range indices with `InvalidArgument`, `request_adapter` picks index 0,
  and adapter destroy is idempotent.
- Device: a valid adapter yields a valid device with zero timeline/timestamp/
  swapchain capability, 256-byte push constants, 16384 2D image limit, 8 color
  attachments, compute/sampled-image/depth support, zero timestamp period, and
  graphics/compute/transfer queue handles reporting family index 0.
- Resources: buffers report their allocation, map/write/read/upload/download
  round-trip bytes, unmapped access and out-of-range transfers fail, and
  uploads complete without deferred work; images upload and read back bytes and
  report their layout; views and samplers track dimensions and default
  anisotropy while anisotropic requests report `Unsupported`; render targets
  with and without depth create, upload, read color and depth, reject
  `read_depth` without depth, and release all embedded objects on destroy;
  exact live/allocated/deferred and cumulative allocation statistics are
  asserted after every step, including rollback-free failure paths that leave
  accounting unchanged.
- Shaders and descriptors: SPIR-V files load with derived stages and expected
  word counts, corrupt magic or wrong stage reports `ShaderLoadFailed` or
  `InvalidArgument`; bind group layouts copy bindings and validate set index,
  device, and descriptor kind, including `Unsupported` for storage images;
  bind groups track completeness and update validity; pipeline layouts
  validate push-constant ranges.
- Pipelines and encoders: caller pipeline caches report size 0 and reject
  `save` with `Unsupported`; graphics and compute pipelines record color
  format, depth usage, topology, vertex binding mask, set serials, and
  compute/graphics kind, and reject wrong-stage or cross-device inputs; the
  encoder validates recording order, pass begin/end, bound pipelines, sets,
  buffers, viewport/scissor bounds, push-constant ranges, and dispatch counts;
  a full graphics plus compute recording run asserts the exact ten-field
  `RenderStats` tuple, propagates uploaded color and cleared depth through the
  test image store, and reports submitted/complete state after
  `submit_and_wait`.
- Driverless paths: `Test` surfaces and swapchains, GPU timers, pipeline-cache
  serialization, and null-device calls report `Unsupported`, `InvalidState`, or
  invalid handles as appropriate; a `Null` instance has zero adapters and
  rejects adapter, device, surface, and resource calls; cross-device pipeline
  and buffer checks report `InvalidArgument`; three nested instance cycles and
  final teardown leave zero live resources with cumulative counters preserved.

Phase 8 stress, failure-injection, fixture, and real-GPU smoke coverage (all
Vulkan-backed, real hardware, not the test backend):

- `stress_resources.nrqba` (210 checks): repeated rounds of allocate, map,
  transfer, draw, compute, and destroy across every resource family,
  interleaved with scope-drop cleanup, asynchronous upload followed by
  immediate destroy, deferred reaping, and block-scoped transient resources.
  After every round live/allocated/deferred counters return to zero while
  cumulative counters grow; the failure-injection phase covers invalid
  arguments, invalid state, unsupported features (anisotropic sampler rollback
  after the color attachment allocation records the genuine allocation while
  live counters return to zero), and cross-device use without disturbing live
  accounting. Draws, dispatches, uploads, and readbacks are checked byte-exact
  or pixel-exact on the GPU.
- `stress_swapchain.nrqba` (54 checks): 18 resize/recreate rounds across four
  window extents with cleared presents and back-to-back frames, abandoned
  frames and ended encoders across same-size recreation every fourth round,
  three minimize/restore cycles, and ordered shutdown.
- `fixtures_graphics.nrqba` (74 checks): every committed shader fixture loads
  with the expected stage and word counts (and the unsupported-stage fixture
  reports `Unsupported`); a fixture pipeline matrix covers topology, cull and
  front-face, sRGB and depth state, a stride-32 vertex layout, 16-byte and
  128-byte push-constant layouts, and cached graphics/compute pipelines; two
  real-GPU smoke workloads run a depth-tested textured quad verified by color
  and depth readback and a compute fill/double chain verified by exact
  storage-buffer download.

Phase 8 documentation and examples: `docs/getting-started.md`,
`docs/api-reference.md`, `docs/guides.md`, and `docs/limitations.md` were added
alongside the architecture, boundary, platform, and validation documents. The
new 2D sprite example (`examples/2d_sprites`) and the existing 3D cube example
(`examples/rotating_cube`) were built and run on the validated machine with
`--frames=3`; each presented 3 frames and exited 0 (`2d_sprites` about 364 ms,
`rotating_cube` about 321 ms, both including startup and warm-up). Example
window output is not read back because swapchain images are color-attachment
only; the example runs check the build, the public API workflow, presentation,
and clean shutdown. Their rendering paths (sprite/quad push constants, combined
image sampling, textured depth-tested mesh) are covered by pixel readback in
the Vulkan-backed tests and fixtures above.

Compiler limitation observed while writing the stress tests: inside a very
large function, repeated direct calls on the same receiver (for example
`device.resource_stats()` or `enc.is_valid()` after a mutation) could return
stale pre-mutation values; the same calls through a small helper function
taking a `borrow ptr` handle returned fresh values, and a small standalone
probe was unaffected. The stress tests therefore read state through helper
functions. This is a compiler issue in the core repository, not library
behavior, and is recorded here as an unresolved requirement.

Hardware note (validated Intel Iris Xe, UMA): all buffer kinds selected memory
type index `1`, which is both `DEVICE_LOCAL` and `HOST_VISIBLE` (and coherent).
Mapping and host access therefore use the direct path on this adapter, and the
non-host-visible `Unsupported` branches (`map`/`write`/`read`) and the synced
staged path for device-local buffers are not exercised on this machine. Staged
GPU transfers are exercised on hardware via images and `upload_async`.

Phase 4 command recording is verified offscreen through image readback; Phase 5
adds windowed rendering through the swapchain (clear/present loop and the
textured depth-tested cube). Swapchain images are not readable through the
public API, so swapchain output is validated by API state checks, successful
presentation, and manual capture of the example window rather than by pixel
readback. All rendering tests run on the same validated Intel adapter; no
other GPU, operating system, or Vulkan driver has been tested.

## Performance notes (Phase 7)

`tests/benchmark_workloads.nrqba` is the committed, repeatable performance
workload. It times pipeline creation, render-target creation, buffer and image
uploads, command recording, submission, and compute dispatch with a monotonic
microsecond clock, prints one label and one integer-averaged
microseconds-per-operation value per scenario, and verifies the final rendered
frame (all pixels red) and compute results (elements 0..3 equal to 0, 1, 2, 3)
so it runs as part of the regular suite. Scenario labels are stable so
successive runs can be compared.

Baseline on the validated Intel Iris Xe adapter (three runs of the workload;
integer-averaged microseconds per operation, warmups excluded):

| Scenario | Label | Measured |
| --- | --- | --- |
| Uncached graphics pipeline create/destroy (device default cache) | `A_uncached_graphics_pipeline_us` | 3–5 |
| Caller-cached graphics pipeline create/destroy | `B_cached_graphics_pipeline_us` | 3 |
| Uncached compute pipeline create/destroy | `C_uncached_compute_pipeline_us` | 2 |
| Solid full-screen frame, `submit_and_wait` | `D1_frame_solid_submit_wait_us` | 257–259 |
| Textured full-screen frame, `submit_and_wait` | `D2_frame_textured_submit_wait_us` | 255–274 |
| Record-only encoder, create through destroy | `D3_record_only_encoder_us` | 2 |
| Record-only encoder through `end()`, no submit | `J2_record_through_end_us` | 2 |
| Record-only encoder with 8 alternating passes | `M_8pass_record_only_us` | 12–13 |
| Two-pass frame, `submit_and_wait` | `I_two_pass_frame_submit_wait_us` | 262–271 |
| Empty encoder, `submit_and_wait` | `J1_empty_submit_wait_us` | 1 |
| Compute: two dispatches with barrier, `submit_and_wait` | `H_compute_dispatch_submit_wait_us` | 260–262 |
| 4 KB image upload (staged path) | `E_image_upload_4kb_staged_us` | 295–331 |
| 4 KB storage buffer upload (host-visible direct path) | `F_buffer_upload_4kb_direct_us` | 0 |
| 8x8 render target create/destroy | `G_render_target_create_destroy_us` | 20–21 |

Effect of the reuse work, measured with the same scenarios before and after:
uncached graphics pipeline create/destroy 4–5 µs to 3 µs (matching cached
creation); empty encoder `submit_and_wait` about 5 µs to 1 µs; recording an
8-pass encoder 15–16 µs to 12–14 µs. Uncached compute pipeline creation stays
at 2 µs; a reused non-empty pipeline cache measured 50–120 µs per call on this
driver, so the compute path keeps a per-call transient cache.

Interpretation: an empty `submit_and_wait` costs about 1 µs while one
submission with rendering or compute work costs about 250 µs of wall time on
this machine. GPU/driver wake-up latency therefore dominates every synchronous
frame scenario, and CPU recording and allocation overhead is a small fraction
of those numbers. On this UMA adapter the storage buffer is host-visible and
device-local, so its 4 KB upload is a direct memory copy (below timer
resolution). Timings are machine- and load-dependent and are not asserted by
the test; only the result checks are. Correctness of the pooled and cached
native objects is verified by `tests/pipeline_reuse.nrqba` and its readback
checks rather than by validation layers.

## Known limitations at this phase

- Sampler anisotropic filtering returns `Unsupported`; device feature
  enablement is not implemented yet.
- Image upload/readback cover the base mip level only. `Image.generate_mipmaps`
  fills upper levels for 8-bit RGBA8/BGRA8 UNORM/sRGB images with linear blits
  and requires `vkCmdBlitImage`; other formats report `Unsupported`, and no API
  reads back a non-base level (tests probe them with an explicit-LOD shader).
  CPU `texture_convert_pixels` does not decode or encode sRGB, does not read
  `Rgba32Float` sources, and does not convert sRGB to `Rgba32Float`.
- Pipeline and bind group limits are fixed for this release: at most 4 vertex
  bindings and 8 vertex attributes per pipeline, 8 descriptor bindings per
  bind group layout, 3 descriptor sets per pipeline layout, and 8 render
  passes per command encoder. No dynamic rendering or storage images are
  exposed yet. Compute recording covers compute pipelines, storage-buffer
  bind groups, push constants, dispatch, coarse compute and
  compute-to-graphics memory barriers, and host readback through `Buffer.download`
  or the compute submodule wrapper; indirect dispatch, per-buffer barriers,
  storage images, and dedicated compute queues are not implemented. No Vulkan
  validation layers are installed, so barrier masks are not layer-verified.
- The render graph is a planner only: it computes execution order,
  dependencies, and an image-layout transition plan, but inserts no barriers
  and allocates no transient or aliased resources. Applications record passes
  and barriers themselves through `CommandEncoder`. Its fixed limits are 32
  resources, 32 passes, 8 reads, and 8 explicit dependencies per pass, 320
  planned transitions, and 1024 edges.
- The built-in material shader uses a single fixed light at +Z with an ambient
  term of 0.25 plus 0.75 Lambert, additive emissive, and no blending.
  Roughness and metallic are passed to custom shaders only. Each material owns
  its own layout and texture, so pipelines are created per material and there
  is no batching or instanced material path.
- 2D drawing consists of the shared quad mesh and clip-space transform/tint
  push constants; there is no sprite batch, atlas, or text renderer, and no
  alpha blending. Device feature selection is not implemented yet. Post-process
  support is a single full-screen triangle pass into a color-only target with
  the caller's fragment shader and one descriptor set; there is no built-in
  effect chain, ping-pong helper, or blending. Render statistics describe
  recorded commands, not GPU execution counters. GPU timers are non-blocking
  query reads that report results only after the recorded submission has
  completed (for example through `submit_and_wait` or `Device.wait_idle`).
  There is no blocking read, and each recorded pair resets the pool and yields
  one sample.
- Buffer and image memory is one allocation per resource (no sub-allocation).
- Deferred tracking holds at most 64 parked resources and 16 pending
  transfers; when the deferred table is full the device flushes before parking.
- Presentation is FIFO-only. `PresentMode.Immediate` and `PresentMode.Mailbox`
  are rejected at swapchain creation with `Unsupported` because the shared
  `vulkan.Swapchain` wrapper does not expose present-mode or old-swapchain
  options. Swapchain images are color attachments only; readback from
  swapchain images is not available.
- Swapchain recreation waits for `vkDeviceWaitIdle` and rebuilds the native
  swapchain and synchronization objects; this is simple and safe but not a
  low-latency resize path. Surface extent handling prefers the surface's
  current extent when defined (as on Win32), so frame extents follow the
  client area rather than the requested window size.
- Frame passes support color with optional depth; there is no multi-target
  frame pass, MSAA, or per-frame dynamic rendering yet.
- Validation layers were unavailable on the validation machine; no
  validation-layer run has been performed. Command recording is therefore
  validated by explicit public-API argument checking-test coverage and pixel/
  depth readback, not by Vulkan validation layers.
- Shaders must be precompiled SPIR-V; there is no GLSL/HLSL compiler in the
  library or test pipeline. `tools/make_spirv.py` is a test-asset helper, not a
  supported shader compiler.

## Release status (`0.1.0`)

`0.1.0` is prepared as a local release candidate on Windows x64. The full
committed suite (31 tests) passes on the validated Intel Iris Xe adapter: 24
Vulkan-backed suites exercise real hardware, and 7 are CPU-only (4
package-import tests, camera math, the render-graph planner, and the
deterministic `BackendKind.Test` suite, which is CPU-side validation and
accounting only and is never GPU evidence). Both examples build and present
frames, the benchmark baselines above were recorded with the committed
workload, and `docs/limitations.md` lists what is unsupported or unverified.
Nothing has been pushed or published; the repository remains on local `main`.
A release rerun of `nirqoba test --no-warnings` over the release sources
reported all 31 tests `ok` with exit status 0.
