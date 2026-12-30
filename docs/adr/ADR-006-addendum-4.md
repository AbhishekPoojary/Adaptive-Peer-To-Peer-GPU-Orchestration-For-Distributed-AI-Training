# ADR-006 addendum 4: one manifest per attempt, and every log frame fenced

**Status:** accepted
**Date:** 2026-12-30

## Context
An independent review of the fencing argument found three places where a
superseded attempt could still act on its job:

1. **A late manifest write.** The lease was checked before a checkpoint object
   was stored, and all attempts shared `manifests/<job>.json`. A manifest write
   that passed the check, stalled, and reached storage after the successor had
   checkpointed replaced the successor's manifest, so a later resume (or the
   model download) went back to the older attempt's checkpoint. Addendum 3
   called this window harmless because blob keys are unique; that is true of
   blobs and was wrong for the manifest.
2. **A slow upload.** The lease was checked before the body was read, and a body
   can take many seconds on a home uplink.
3. **An open log stream.** The epoch was checked when the WebSocket connected
   and never again, so a superseded agent could keep adding log lines, metrics
   and resume events.

## Decision
* The orchestrator stores a manifest as `manifests/<job>/e<lease epoch>.json`,
  using the epoch of the lease that authorised the write. The trainer still asks
  for `manifests/<job>.json`, so **no trainer image or agent changes**. A read
  resolves to the highest epoch that has a manifest, then to the old shared name
  for jobs checkpointed before this change. A successor's first write copies its
  predecessor's history forward, because the trainer reads the manifest, appends
  and writes it back.
* The lease is checked a second time after the body has arrived.
* The lease is checked before each log, metric or resume frame is stored, and a
  superseded stream is closed with 4409. Frames of an attempt that finished
  (`COMPLETED`, `FAILED`) at the current epoch are still accepted, since its last
  lines can arrive after its result.

## Consequences
* A superseded attempt can no longer change what its job resumes from.
* A blob whose lease is lost between the second check and the storage write is
  still stored. Nothing points to it from the successor's manifest.
* The frame check takes no lock, so a lease lost between the check and the insert
  can still land the one frame in hand, recorded under its own lease id. Closing
  that would need a lock on the job row for every log line, which would contend
  with renewal and failure detection.
* A trainer given `S3_*` credentials directly bypasses the orchestrator and is
  not covered. No installed peer runs that way.
* Each frame costs one more indexed read, and each manifest read one listing.
* Rolling the orchestrator back leaves manifests written since then unread.
