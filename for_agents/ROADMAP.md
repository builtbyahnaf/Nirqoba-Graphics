\# Nirqoba Graphics — Foundation \& MVP Roadmap



\*\*Project:\*\* Nirqoba Graphics  

\*\*Package:\*\* `nirqoba\_graphics`  

\*\*Primary alias:\*\* `gfx`  

\*\*Starting baseline:\*\* Nirqoba `1.1-stable`  

\*\*Target:\*\* Modular Vulkan-first graphics library  

\*\*Initial platform:\*\* Windows x64  

\*\*Target maturity:\*\* Functional, tested graphics library MVP



\---



\## Development rules



1\. Build primarily in Nirqoba. C++ is permitted only for genuinely missing runtime/platform/compiler integration, not as a shortcut for implementing the library.

2\. Reuse and improve existing `lib/vulkan/`, `lib/win32/`, and `lib/std/math3d.nrqba`. Do not create duplicate Vulkan loaders, window systems, or math implementations.

3\. Keep the public API backend-independent. Vulkan is the first implementation backend, not the public programming model.

4\. Support both root-package aliases and independently imported public submodules.

5\. Resolve module dependencies at compile time wherever possible. Importing a subsystem must not initialize a GPU or allocate resources.

6\. Use deterministic ownership and explicit resource lifetimes. GPU resources must not be destroyed while still referenced by in-flight GPU work.

7\. Prioritize peak runtime performance. Accept compile-time processing, specialization, and caching where beneficial.

8\. Never introduce unnecessary runtime dispatch, allocation, abstraction layers, or copying in hot paths.

9\. If Nirqoba lacks a required language, compiler, runtime, or standard-library capability, build that foundation first. Record it in `TODO.md`; do not silently introduce workarounds.

10\. Preserve existing project documentation and historical version logs. Only make scoped, additive changes.

11\. Use GitHub-conventional commit messages, with at least 40 meaningful atomic commits across this roadmap. No artificial commit splitting.

12\. No AI attribution or `Co-authored-by` trailers.

13\. Avoid repeatedly running complete test suites during implementation. Run relevant suites after each phase is implemented, fix failures, and rerun only necessary tests.

14\. Every phase must finish with documentation, regression coverage, and a verified commit.

15\. Never claim unsupported platforms or untested GPU functionality as supported.



\---



\# Phase 1 — Architecture, Package \& Public API



\*\*Objective:\*\* Establish Nirqoba Graphics as a proper built-in library with a clean architecture and import system.



\### Implementation



\- \[ ] Audit existing Vulkan, Win32, math3d, image, and font implementations.

\- \[ ] Establish the package under `lib/nirqoba\_graphics/`.

\- \[ ] Create `Nirqoba.toml` and the root `graphics.nrqba` entry point.

\- \[ ] Establish public module visibility and internal implementation boundaries.

\- \[ ] Support:

&#x20; - `import nirqoba\_graphics as gfx;`

&#x20; - `import nirqoba\_graphics.render as ngr;`

&#x20; - `import nirqoba\_graphics.vulkan as vk;`

\- \[ ] Support multiple independently imported subsystems.

\- \[ ] Ensure transitive dependencies are resolved correctly.

\- \[ ] Prevent duplicate compilation or initialization of shared dependencies.

\- \[ ] Ensure importing a module has no unintended GPU or operating-system side effects.

\- \[ ] Establish common naming, error, and versioning conventions.

\- \[ ] Define the backend abstraction and capability model.

\- \[ ] Document the public API boundaries.



\*\*Critical:\*\* Verify dotted package imports against the actual compiler. If unsupported, implement the missing compiler/module-resolver capability as a separate prerequisite and document it in the core repository's `TODO.md`.



\### Expected structure



\- Root package API.

\- Public subsystem interfaces.

\- Internal implementation layer.

\- Backend abstraction.

\- Package-level documentation.



\### Commits



1\. `feat(graphics): establish graphics package foundation`

2\. `feat(graphics): define public module architecture`

3\. `feat(compiler): support required package submodule imports` (only if genuinely missing)

4\. `feat(graphics): introduce backend abstraction interfaces`

5\. `test(graphics): verify package imports and dependency isolation`



\### Acceptance criteria



\- Both import styles work.

\- Selective imports compile independently.

\- No unnecessary subsystem initialization.

\- No duplicated shared dependencies.

\- Existing Nirqoba projects remain unaffected.



\---



\# Phase 2 — Graphics Core \& Vulkan Backend Integration



\*\*Objective:\*\* Establish the device, adapter, surface, and backend lifecycle.



\### Implementation



\- \[ ] Introduce common graphics types:

&#x20; - `Device`

&#x20; - `Adapter`

&#x20; - `Surface`

&#x20; - `Queue`

&#x20; - `DeviceInfo`

&#x20; - `DeviceCapabilities`

&#x20; - `GraphicsError`

\- \[ ] Implement graphics backend selection and initialization.

\- \[ ] Integrate the existing Vulkan dynamic loader.

\- \[ ] Reuse existing Vulkan instance and device dispatch.

\- \[ ] Implement physical GPU enumeration.

\- \[ ] Implement graphics queue selection.

\- \[ ] Implement device capability and feature discovery.

\- \[ ] Implement optional extension discovery.

\- \[ ] Introduce structured initialization errors.

\- \[ ] Implement deterministic shutdown.

\- \[ ] Separate window creation from graphics surface creation.

\- \[ ] Integrate existing Win32 Vulkan surface support.

\- \[ ] Handle unavailable drivers, missing extensions, and unsupported hardware.

\- \[ ] Ensure all initialization failures roll back previously acquired resources.



\### Public API direction



```rust

import nirqoba\_graphics as gfx;



var gfx.Instance instance = gfx.Instance.create();



var gfx.Adapter adapter = instance.request\_adapter();



var gfx.Device device = adapter.request\_device();



var gfx.Queue queue = device.graphics\_queue();

```



Illustrative API; finalize signatures against actual Nirqoba syntax and ownership rules.



\### Commits



6\. `feat(graphics): introduce core graphics types`

7\. `feat(graphics): implement adapter enumeration`

8\. `feat(graphics): implement device lifecycle`

9\. `feat(graphics): integrate existing Vulkan backend`

10\. `test(graphics): cover device initialization and rollback`



\### Acceptance criteria



\- Real Vulkan devices can be enumerated.

\- Device creation works through the public API.

\- Vulkan implementation details remain internal.

\- Device teardown is deterministic.

\- Failure paths do not leak resources.



\---



\# Phase 3 — GPU Resources \& Memory Management



\*\*Objective:\*\* Build a reliable resource-management foundation.



\### Implementation



\- \[ ] Introduce GPU resource abstractions.

\- \[ ] Implement GPU buffers:

&#x20; - Vertex buffers.

&#x20; - Index buffers.

&#x20; - Uniform buffers.

&#x20; - Storage buffers.

&#x20; - Staging buffers.

\- \[ ] Implement Vulkan memory-type selection.

\- \[ ] Implement device-local and host-visible allocations.

\- \[ ] Introduce allocation alignment and memory requirement validation.

\- \[ ] Implement buffer mapping and unmapping.

\- \[ ] Implement safe buffer uploads and downloads.

\- \[ ] Implement image allocation.

\- \[ ] Implement image views.

\- \[ ] Implement samplers.

\- \[ ] Implement texture upload and staging transfers.

\- \[ ] Support mip-level metadata and image formats.

\- \[ ] Introduce resource handles and validation.

\- \[ ] Implement deferred GPU-resource destruction.

\- \[ ] Integrate resource ownership with CDMM.

\- \[ ] Prevent use-after-free and double destruction.

\- \[ ] Track resource memory usage and allocation statistics.



\### Important design requirement



CPU ownership and GPU execution lifetime are different.



A resource can leave CPU scope while a submitted command buffer still references it.



Implement deferred destruction tied to verified GPU completion, using fences initially and timeline synchronization where supported.



Do not rely on ordinary lexical destruction alone.



\### Commits



11\. `feat(graphics): introduce GPU resource abstractions`

12\. `feat(graphics): implement buffer allocation and mapping`

13\. `feat(graphics): implement GPU image and sampler resources`

14\. `feat(graphics): add deferred GPU resource destruction`

15\. `test(graphics): verify resource ownership and lifetime safety`



\### Acceptance criteria



\- Buffers and images can be allocated and released.

\- Uploads and readbacks work.

\- Alignment and memory-type requirements are respected.

\- In-flight resources cannot be prematurely destroyed.

\- Allocation failures are reported correctly.



\---



\# Phase 4 — Shaders, Pipelines \& Command Recording



\*\*Objective:\*\* Create a reusable programmable rendering foundation.



\### Implementation



\- \[ ] Implement shader modules and SPIR-V loading.

\- \[ ] Validate SPIR-V headers and module integrity.

\- \[ ] Introduce shader-stage abstractions.

\- \[ ] Introduce vertex layouts and attribute descriptions.

\- \[ ] Implement pipeline layouts.

\- \[ ] Implement descriptor set layouts.

\- \[ ] Implement descriptor allocation and updates.

\- \[ ] Introduce backend-independent bind-group/resource-binding concepts.

\- \[ ] Implement graphics pipeline creation and caching.

\- \[ ] Implement pipeline configuration validation.

\- \[ ] Introduce command pools and command buffers.

\- \[ ] Implement command encoders.

\- \[ ] Implement render-pass recording.

\- \[ ] Implement pipeline binding.

\- \[ ] Implement vertex and index buffer binding.

\- \[ ] Implement viewport and scissor operations.

\- \[ ] Implement indexed and non-indexed drawing.

\- \[ ] Implement command submission and synchronization.



\### Public API direction



```rust

var gfx.Shader vertex = device.create\_shader("vertex.spv");

var gfx.Shader fragment = device.create\_shader("fragment.spv");



var gfx.Pipeline pipeline = device.create\_graphics\_pipeline(

&#x20;   vertex,

&#x20;   fragment

);



var gfx.CommandEncoder encoder = device.create\_command\_encoder();



encoder.set\_pipeline(pipeline);

encoder.draw(3);

```



Illustrative API.



\### Commits



16\. `feat(graphics): add shader module management`

17\. `feat(graphics): implement pipeline layouts and bindings`

18\. `feat(graphics): introduce graphics pipeline abstraction`

19\. `feat(graphics): implement command encoder and draw commands`

20\. `test(graphics): validate pipeline and command recording`



\### Acceptance criteria



\- Shaders load and validate.

\- Pipelines can be created and reused.

\- Commands can be recorded and submitted.

\- Descriptor resources are correctly bound.

\- Invalid resource and pipeline combinations produce useful errors.



\---



\# Phase 5 — Presentation, Swapchains \& First Rendering MVP



\*\*Objective:\*\* Produce reliable, visible, hardware-accelerated rendering through the public API.



\### Implementation



\- \[ ] Introduce a backend-independent presentation interface.

\- \[ ] Integrate existing Vulkan swapchain implementation.

\- \[ ] Implement frame acquisition and presentation.

\- \[ ] Implement configurable frames in flight.

\- \[ ] Implement synchronization primitives.

\- \[ ] Implement swapchain recreation.

\- \[ ] Handle minimized and zero-sized windows.

\- \[ ] Handle out-of-date and suboptimal presentation results.

\- \[ ] Implement clear-color rendering.

\- \[ ] Implement vertex-buffer rendering.

\- \[ ] Implement indexed drawing.

\- \[ ] Implement depth attachment support.

\- \[ ] Implement texture sampling.

\- \[ ] Implement basic rasterization configuration.

\- \[ ] Add a complete rotating textured 3D mesh example.

\- \[ ] Verify cleanup after window closure and rendering failures.



\### First major milestone



A Nirqoba application should be able to:



1\. Create a window.

2\. Initialize graphics.

3\. Select a GPU.

4\. Create buffers and textures.

5\. Load shaders.

6\. Create a rendering pipeline.

7\. Submit drawing commands.

8\. Present rendered frames.

9\. Shut down without resource leaks.



\### Commits



21\. `feat(graphics): introduce presentation abstraction`

22\. `feat(graphics): implement swapchain and frame lifecycle`

23\. `feat(graphics): add depth and texture rendering`

24\. `feat(graphics): complete first public 3D rendering workflow`

25\. `test(graphics): validate complete Vulkan rendering lifecycle`



\### Acceptance criteria



\- A real GPU renders a visible 3D object.

\- Rendering is performed through Nirqoba Graphics APIs.

\- Swapchain recreation works.

\- Synchronization is correct.

\- No known resource leaks or synchronization errors remain.



\---



\# Phase 6 — Rendering Architecture \& Mathematical Foundations



\*\*Objective:\*\* Make the library reusable for larger applications instead of being a collection of drawing commands.



\### Implementation



\- \[ ] Introduce a camera abstraction.

\- \[ ] Integrate and improve existing `math3d` functionality.

\- \[ ] Add quaternion support where missing.

\- \[ ] Add transform composition utilities.

\- \[ ] Implement reusable render targets.

\- \[ ] Implement depth and color attachment management.

\- \[ ] Introduce render-pass abstractions.

\- \[ ] Implement an initial render graph.

\- \[ ] Track resource dependencies between render passes.

\- \[ ] Derive required resource transitions and synchronization.

\- \[ ] Validate read/write hazards.

\- \[ ] Implement mesh abstractions.

\- \[ ] Implement vertex and index layout management.

\- \[ ] Introduce material abstractions.

\- \[ ] Support basic material parameters.

\- \[ ] Implement texture/material binding.

\- \[ ] Add basic 2D drawing support.

\- \[ ] Add reusable 3D scene rendering utilities.



\### Render graph requirements



The initial graph must support:



\- Resource declarations.

\- Pass declarations.

\- Read/write dependencies.

\- Execution ordering.

\- Attachment compatibility.

\- Resource transition planning.

\- Cycle and dependency validation.



Do not prematurely build a complex render graph scheduler or transient-resource aliasing system before the basic dependency model is correct.



\### Commits



26\. `feat(graphics): introduce camera and transform abstractions`

27\. `feat(graphics): implement reusable render targets`

28\. `feat(graphics): introduce render graph foundation`

29\. `feat(graphics): add mesh and material abstractions`

30\. `test(graphics): validate render graph and scene rendering`



\### Acceptance criteria



\- Multiple render passes work.

\- Resource hazards are detected.

\- Camera transformations work correctly.

\- Meshes and materials can be reused.

\- The rendering architecture is not tied to a particular application.



\---



\# Phase 7 — Compute, Utility Systems \& Performance



\*\*Objective:\*\* Expand Nirqoba Graphics beyond conventional raster rendering.



\### Implementation



\- \[ ] Introduce compute shader support.

\- \[ ] Implement compute pipelines.

\- \[ ] Implement compute resource bindings.

\- \[ ] Implement dispatch commands.

\- \[ ] Validate compute-to-graphics synchronization.

\- \[ ] Implement GPU buffer readback for compute results.

\- \[ ] Introduce GPU capability-dependent feature selection.

\- \[ ] Add texture format conversion utilities where necessary.

\- \[ ] Add texture mipmap generation.

\- \[ ] Introduce basic post-processing support.

\- \[ ] Add render statistics.

\- \[ ] Add resource allocation statistics.

\- \[ ] Add GPU timing support where available.

\- \[ ] Benchmark resource allocation and command submission.

\- \[ ] Optimize repeated pipeline creation.

\- \[ ] Reduce unnecessary CPU-to-GPU transfers.

\- \[ ] Verify zero-copy or direct-mapping paths where supported.



\### Performance priorities



\- Minimize allocations during frame execution.

\- Reuse command pools and buffers.

\- Cache pipelines and immutable state.

\- Avoid unnecessary synchronization.

\- Batch resource uploads.

\- Minimize CPU/GPU stalls.

\- Keep the common rendering path predictable.



Do not introduce speculative optimizations without measurements.



\### Commits



31\. `feat(graphics): introduce compute pipeline support`

32\. `feat(graphics): implement compute dispatch and synchronization`

33\. `feat(graphics): add texture utilities and post-processing foundations`

34\. `perf(graphics): optimize resource and pipeline reuse`

35\. `test(graphics): benchmark rendering and compute workloads`



\### Acceptance criteria



\- Compute pipelines can execute real GPU work.

\- Compute results can be retrieved safely.

\- Graphics/compute synchronization is correct.

\- Performance measurements are reproducible.

\- No unsupported GPU capabilities are assumed.



\---



\# Phase 8 — Portability, Hardening \& MVP Release



\*\*Objective:\*\* Establish a reliable, documented, distributable graphics library.



\### Implementation



\- \[ ] Audit all platform-specific code.

\- \[ ] Keep Win32 surface handling isolated from the public API.

\- \[ ] Establish Linux surface/backend integration requirements.

\- \[ ] Investigate supported Linux window-system integration and dependencies.

\- \[ ] Implement Linux Vulkan integration only when the platform prerequisites are available and testable.

\- \[ ] Introduce a deterministic test backend for CPU-side API, resource-state, and command-validation tests.

\- \[ ] Ensure test-backend behavior is never presented as real GPU execution.

\- \[ ] Add failure-injection tests.

\- \[ ] Add repeated initialization and shutdown tests.

\- \[ ] Add resource lifetime stress tests.

\- \[ ] Add swapchain recreation stress tests.

\- \[ ] Add graphics integration fixtures.

\- \[ ] Add real-GPU smoke tests.

\- \[ ] Add shader and pipeline fixtures.

\- \[ ] Add performance benchmark baselines.

\- \[ ] Write the complete public API reference.

\- \[ ] Write installation and project integration documentation.

\- \[ ] Write shader and resource usage guides.

\- \[ ] Provide minimal 2D and 3D examples.

\- \[ ] Document known limitations and unsupported capabilities.

\- \[ ] Prepare the first `0.1.0` release candidate.



\### Commits



36\. `feat(graphics): establish platform backend boundaries`

37\. `test(graphics): add deterministic backend validation`

38\. `test(graphics): complete resource and rendering stress coverage`

39\. `docs(graphics): publish API reference and examples`

40\. `release(graphics): prepare graphics library 0.1.0`



\### Acceptance criteria



\- Windows x64 Vulkan backend passes the full graphics test suite on supported hardware.

\- Existing Nirqoba regression suites remain green.

\- Deterministic tests run without requiring a physical GPU.

\- Platform limitations are explicitly documented.

\- All examples build and run.

\- No known critical or high-severity correctness, memory, or synchronization issues remain in the validated scope.



\---



\# 4. Initial MVP scope



The first release should not attempt to compete with a mature game engine.



It should deliver a dependable graphics programming foundation.



\*\*Required for 0.1.0:\*\*



\- Backend-independent public API.

\- Vulkan backend.

\- Device and queue management.

\- Buffers and GPU memory.

\- Textures and samplers.

\- SPIR-V shader loading.

\- Graphics pipelines.

\- Descriptor/resource bindings.

\- Command recording.

\- Swapchains and presentation.

\- Basic 2D and 3D rendering.

\- Depth testing.

\- Camera and transform utilities.

\- Resource lifetime management.

\- Structured errors.

\- Examples, tests and documentation.



\*\*Not required for 0.1.0:\*\*



\- Complete game engine.

\- Visual editor.

\- Visual scripting.

\- Physics engine.

\- Animation editor.

\- Full scene editor.

\- Advanced global illumination.

\- Ray tracing.

\- Full cross-platform support.

\- Mobile graphics backends.

\- Production-ready macOS support.



These can become later milestones.



\---



\# 5. Quality assurance requirements



Every phase must have meaningful automated tests.



\### Correctness

\- Exact resource sizes and alignments.

\- C ABI compatibility.

\- Valid resource state transitions.

\- Correct pipeline and descriptor validation.

\- Correct rendering output.

\- Correct command ordering.



\### Memory safety

\- No leaks.

\- No double destruction.

\- No use-after-free.

\- No premature GPU resource destruction.

\- Correct failure rollback.

\- Correct allocator provenance.



\### Vulkan validation

\- Enable validation layers when available.

\- Check synchronization hazards.

\- Check invalid descriptors.

\- Check resource lifetime violations.

\- Check swapchain lifecycle.

\- Check device-loss and error paths.



\### Performance

\- Record CPU submission overhead.

\- Measure allocation overhead.

\- Measure upload/readback costs.

\- Measure pipeline creation and reuse.

\- Measure frame execution where GPU timing is available.



Separate CPU timings from GPU timings. Never report CPU submission time as GPU rendering time.



\### Platform validation

\- Windows x64 is the initial required target.

\- Linux requires native build and actual Vulkan hardware/ICD validation before claiming Vulkan support.

\- macOS remains deferred until its backend is independently implemented and tested.



A skipped test is not a passing test.



\---



\# 6. Project completion definition



Nirqoba Graphics 0.1.0 should be considered ready when an independent developer can:



1\. Install Nirqoba.

2\. Import `nirqoba\_graphics` or selected submodules.

3\. Create a native window.

4\. Initialize a supported graphics device.

5\. Load shaders.

6\. Create GPU resources.

7\. Render 2D and 3D geometry.

8\. Use textures and materials.

9\. Execute rendering commands.

10\. Present frames reliably.

11\. Handle resizing and shutdown.

12\. Build and run documented examples.



All without directly interacting with raw Vulkan handles in ordinary application code.



\*\*The end goal:\*\* Nirqoba developers should be able to build graphics applications using Nirqoba Graphics, while the library handles the underlying GPU complexity.



One language. One coherent graphics foundation. No mandatory external graphics-language dependency.

