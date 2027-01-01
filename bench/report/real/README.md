# Real-fleet results (12 Oct 2026)

Measured on the live orchestrator (Azure B1s, 1 vCPU, 1 GB RAM, India South
Central) with real volunteer machines. Produced by `bench/real/experiment.py`
and `bench/real/recovery_local.py`; nothing simulated.

## Fleet

| Node | Hardware | Network | Runtime |
|---|---|---|---|
| node-03 | RTX 3050 Laptop 4 GB, 16 cores | phone hotspot | Docker |
| node-02 | CPU only, 12 cores | phone hotspot | Docker |
| node-08 | RTX 3050 Laptop 6 GB, 16 cores | lab LAN | Docker (morning only) |
| node-06, node-07 | CPU only, 12 cores | lab LAN | no Docker (morning only) |

Placement, recovery and scaling used node-03 and node-02 only.

## Conditions that matter when reading the numbers

- **Failure detector**: `PHI_ACCRUAL_ACCEPTABLE_PAUSE_SECONDS=8.0` (default 2.0).
  At 2.0, hotspot jitter and server stalls caused repeated false failures; see
  `20261012-heartbeats.csv` for the real inter-arrival data behind the change.
- **Server memory**: `vm.swappiness=10` from 09:40 UTC; before it, swap stalls
  on the 1 GB server delayed every node's heartbeats at once.
- **Lab PCs**: CPU training starved the agent's heartbeats until the trainer
  ran below normal priority (commit 3323b68); the lab PCs left before they
  picked that fix up, so no lab result after it exists yet.
- **Speed term**: learned from a learning round (`*-scaling-learn*`) before the
  placement run; GPU ~6,000 images/s, CPU ~500 images/s (CIFAR-10, SmallCNN).
- **Round-robin in `placement`**: schedulers were interleaved one job at a
  time, so round-robin's turn always came after six GPU placements and picked
  the CPU node every time. In steady state it would alternate.
- **Recovery timings** subtract this PC's kill time from the server's event
  times: two clocks, up to about a second apart.

## Headline numbers

- Placement (CIFAR-10, n=10 each): adaptive 21.2 ± 3.9 s; without the speed
  term 53.6 ± 41.1 s (p=0.027); round-robin 90.2 ± 11.0 s (p=0.0001);
  least-loaded 21.2 ± 2.8 s (no difference on this two-node fleet).
- Recovery (n=10): detected 10.7 ± 3.7 s, restarted 13.4 ± 3.6 s, resumed
  from checkpoint 16.4 ± 3.5 s after the kill; 10/10 resumed from a checkpoint.
- Scaling (12 jobs): GPU alone 235 s; GPU + CPU 340 s -- the CPU node's
  ~100 s jobs straggle. Completion-time-aware placement is the planned fix.

## 13 Oct 2026: completion-time-aware placement

Same two laptops; friend's hotspot unstable all day (failed checkpoint uploads,
lease losses), this PC's hotspot dropped for >30 s once.

| Run | Machines | 12-job makespan | Extra attempts | Valid |
|---|---|---|---|---|
| adaptive (min completion time), r1 | 2 | 243 s | 2 | yes |
| adaptive_no_defer (greedy), r1 | 2 | 287 s | 3 | yes |
| adaptive, r2 | 1 (node-02 offline) | 233 s | 1 | no: one machine |
| adaptive_no_defer, r2 | 2 | 1269 s | 6 | no: network churn |

Before the overrun fix (commit 56c548f) the first version held the queue
behind a job that overran its estimate: 639 s for the same 12 jobs (run
discarded; number kept here as the evidence for the fix). To repeat on the lab
LAN with more machines before drawing a statistical conclusion.

## 29 Oct 2026: lab session (LAB_RUNBOOK steps 1-2, stopped about 11:52 IST)

Summarised from the three `20261029*` files; nothing below is estimated. The
team should add each machine's network (LAN or hotspot) and runtime mode for
this day, which the result files do not record.

| Run | Fleet | Jobs done | Extra attempts | Makespan | Placed on | Usable |
|---|---|---|---|---|---|---|
| learn-lab-oct29 (round-robin) | node-02, -03, -06, -07 | 6 of 8 (2 still running) | 4 | 201 s | node-03: 4, node-02: 2 | partly: lab PCs finished no job |
| learn-lab2-oct29 (round-robin) | node-02, -03 | 6 of 6 | 28 (one job 14 attempts) | 1282 s | node-03: 6 | no: lease churn |
| mct-adaptive-r1 (adaptive) | node-02, -03 | 12 of 12 | 12 | 826 s | node-03: 12 | no: no paired greedy run |

- The runbook step 2 pair never completed: `mct-adaptive_no_defer-r1` was not
  run, so `analysis.py` reports no MCT block. The validity rule (same machines
  online for both runs) cannot be checked for an unpaired run.
- The lab PCs (node-06, node-07) completed no job, so the trainer-priority fix
  is still unmeasured (step 4).
- `mct-adaptive-r1` took 3.4 times longer than the 13 Oct adaptive run (243 s)
  on the same two laptops. Placement barely differed (12 of 12 jobs on node-03
  against 11 of 12), so the 12 extra attempts are the likely cause; the files
  do not record why the attempts failed.

## 23 Dec 2026: deferral pairs, five-machine placement, coordinator stalls

Machines: node-02 (this PC, CPU only, phone hotspot; also ran the experiment
client), node-03 (RTX 3050, phone hotspot), node-08 (RTX 3050 6 GB, Wi-Fi),
node-12 (Colab, T4, on a teammate's account), node-13 (Kaggle, 2 x T4), node-14 (Colab, T4, joined after
node-12 reached its usage limit). Notebooks ran the agent unsandboxed.

| Time (UTC) | File label | Fleet | Result | Use |
|---|---|---|---|---|
| 07:42-08:26 | learn-lab3, 3b, 3c, 3d | node-02, -03, -08 | 11, 2, 4, 5 extra attempts | stability checks only |
| 09:56, 10:00 | learn-cloud3, 3b | node-02, -12, -13 | 3 and 1 extra attempts; coordinator stalls | probe evidence only |
| 10:53-11:35 | - | - | coordinator down (HTTP 502), no test jobs running | - |
| ~11:35 | - | - | VM resized from B1s (1 GB) to B1ms (2 GB) | - |
| 11:42 | learn-b1ms | node-02, -12, -13 | 12/12, 0 extra attempts | check |
| 11:43-12:08 | mctlab-* (5 pairs, ABBA order) | node-02, -12, -13 | 120/120, 0 extra attempts, none repeated | **paper** |
| 12:37, 12:46, 13:26 | learn-lab5, 5b, 5c | five machines | 1, 0, 1 extra attempts | checks |
| 13:33-13:52 | placement-lab5 | node-02, -03, -08, -13, -14 | 32/32, 0 extra attempts | **paper** |

- Pair rule, set before the first pair: repeat a pair if a machine is missing, a
  job unfinished or an attempt lost in either run.
- Five-machine checks (limit: 8 s silence, no lost attempt): node-03 failed all
  three (9.2 s and a lost job; 15.2 s; a lost job), node-08 failed the third
  (10.7 s). They were to be excluded; before any placement result existed the
  team decided to keep both.
- node-08's user watched YouTube from 13:33 to 13:53 UTC. node-03 was marked
  offline for about 10 s at 13:49 while no job ran on it.
- `20261223-coordinator-probes.json`: one probe per second of the coordinator and a
  control site, heartbeat gaps over 5 s, and host statistics from the server report.
- `20261223-decisions.json`: the scheduler's audit records for the runs above.
- All real-fleet results before this day ran on the 1 GB coordinator (up 79 days,
  about 250 GB swapped in), so their absolute times may be inflated.

## 30 Dec 2026: crash tests with random kills and network cuts

Machines: node-03 (victim) and node-02 (survivor, also ran the experiment client), on
separate phone hotspots. Coordinator: B1ms, commit 496387d (checkpoints and logs fenced
per attempt). Times count from the last heartbeat received, on the coordinator's clock.

| File | Trials | Use |
|---|---|---|
| `20261230T124442-crash-practice.json` | 1 | practice, not counted |
| `20261230T130925-crash-kill.json` | 10 kills, random delay 15-60 s, 1 round repeated | **paper** |
| `20261230T135235-crash-cut.json` | 3 network cuts, random delay 15-40 s | **paper** |
| `20261230-checkpoint-uploads.json` | uploads accepted and refused per lease | **paper** |

- Repeated round: job 82558e12 had moved or ended before the kill; cause unknown.
- Not in the cut file: four jobs were cancelled before its first trial (c31b612b,
  2731f002, 26ab1254, 3db35ecd). The script did not record such jobs; it does now.
- c31b612b had been reassigned before any fault, yet node-03 trained it to the last step.
  All 25 of its uploads were refused. The likely cause, an agent that lost its lease while
  the container was starting, is fixed in the agent and covered by a test.
- `estimated step at the fault` is extrapolated from the job's log, not measured.
- `docs/paper/upload_log.py` made the upload counts from the coordinator's log, which stays
  private because it contains network addresses. Refusals include jobs that the experiment
  cancelled itself; `replaced` marks attempts that had a successor.
