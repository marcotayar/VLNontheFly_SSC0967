# Recorded planner occupancy slice

New isolated simulation repeat of ArchVizTinyHouseDay P003 frame25 with scripted MIDDLE-LEFT; no VLM. Diagnostic code commit3b6d369; full runner/protocol in simulation/mujoco/README.md.

slice.csv.gz contains all57,600 horizontal voxels at z in [1.1,1.3)m (requested1.2m), resolution0.2m, synchronously dumped in the planner goal callback. metadata.json gives coordinate origin, timestamps, raw start/goal cells and plotting colors. planner.log confirms the rejection. This is a new repeat, not recovered state from the original run.

Triangle=start, X=goal. Cropped figure spans x[-2.4,1.6], y[-0.8,3.2]m with equal scales. Off-white=recent observed free, gray=unknown, light blue=inflated non-occupied (may include unknown/stale), dark blue=positive occupied evidence. The selected surface at another altitude is omitted. No trajectory is shown.

The start cell is free, inflation0. The goal cell has evidence-1 and age0ms but inflation count7 and reason1, so the planner rejects it. Diagnostic reason codes prioritize inflation. Neighboring-height obstacles can also contribute to inflation.

The incomplete simulated RGB-D geometry can contain artifacts. This is not evidence of a physical obstacle, sofa inaccessibility or collision safety. Synchronous dump I/O changes timing, so this run is not a planner latency benchmark.

Source CSV SHA256: baa60408673c506c734bb2afed88a327dda234ce310edf8ded90d50b038c008b
