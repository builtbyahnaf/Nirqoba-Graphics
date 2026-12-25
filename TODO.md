# Nirqoba Graphics — TODO

Tracking for the `0.2.1-beta` milestone: **Advanced GPU Resources & Memory
Architecture**. Each completed item lists the commit(s) that landed it. The
capability-gap table records features that could not be implemented because a
required Nirqoba language, compiler, runtime, or SDK binding capability was
missing (see `docs/limitations.md` for user-facing gaps).

## 0.2.1-beta scope

- [x] Device-local and host-visible memory pools with suballocation
  (alignment, memory-type selection, dedicated allocations, persistent
  mapping) — `6aa7aa1`
- [x] Dedicated allocation placement fix, budget-aware block reclamation,
  page-sized tight fallback — `302003d`
- [x] Public memory policy and statistics API (`MemoryPolicy`, `MemoryStats`,
  `memory_policy`, `set_memory_policy`, `memory_stats`, `trim_memory`) —
  `11fdb28`
- [x] Tests for pooling, policy, statistics, fragmentation, budget, mapping,
  and the test backend — `d88cc41`
- [x] Explicit readback buffer kind
- [x] More image formats, format-feature discovery, and usage validation
- [ ] Depth/stencil formats and views
- [ ] Storage images with descriptor integration
- [ ] Timeline semaphores and improved fence/timeline deferred retirement
- [ ] Explicit device-loss policy (no false recovery claims)
- [ ] New examples: pooling/suballocation, storage-image compute,
  depth/stencil, readback, async transfers/deferred destruction, high-volume
  creation/reuse
- [ ] Benchmarks against the `0.1.0` baselines
- [ ] Deterministic tests, failure injection, stress, real-hardware validation
- [ ] Documentation, CHANGELOG, and version bump to `0.2.1-beta`

## Capability gaps (policy §7)

Each feature is checked against the Nirqoba language, compiler, runtime, and
`lib/vulkan` bindings before implementation. A missing capability is documented
here and in `docs/limitations.md`; the dependent feature is not emulated with
workarounds, and independent work continues. Requirements that belong in the
core Nirqoba repository are listed for its own `TODO.md`.

| Feature | Missing capability | Impact | Core Nirqoba requirement |
| --- | --- | --- | --- |
| _(none recorded yet)_ | | | |

## Known follow-ups

- `nirqoba test --no-warnings` full-suite runs are recorded in
  `docs/validation.md`; per-test runs during development use the local scratch
  runner (not committed).
- Keep `README.md` local changes unstaged; it predates this milestone.
