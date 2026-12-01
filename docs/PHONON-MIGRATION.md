# English and Bella voice migration

Listening accepted; production validation remains outstanding.

## Current candidate — 1 December2026

Briar owns branch `feat/phonon-bryony-news`. Alex accepted both full-bulletin
Bryony samples. The image is published as
`dynamicdevices/audionews-digest:phonon-bryony-0.1.6-20261201-5694df5`.
Independent registry readback verified manifest
`sha256:d274c7f444cc45d309865fe617b53cea37d8fafcae7caba18b5a1a697f82de2d`
and the matching local configuration digest below. The workflow pins that
immutable manifest. Next: local review, exact-head CI, merge and live validation.

The earlier repaired daily run `46746371459` generated all three editions and
committed them, but Pages deployment failed: the artifact list omitted the just
finalized Pages upload while showing four older artifacts. Later REST readback
showed all five artifacts. Upload and deployment now use dependent jobs to avoid
that immediate same-job handoff. This addresses the observed visibility race;
successful deployment still needs live proof. The website archive is about
2.1GB, above Pages' recommended 1GB size; no existing content was removed.

All 30 offline tests passed inside the published image with no network, a read-only
filesystem, no Linux capabilities, no-new-privileges and the caller's non-root UID.
The application code was mounted read-only. This is local integration evidence,
not a completed GitHub CI run or an independent review.

Two complete saved30November transcripts were rendered without network access:

| Edition | Words | Audio | Synthesis time |
| --- | ---: | ---: | ---: |
| English |479|174.72s|43.40s|
| Bella |285|117.84s|29.73s|

Lossless WAVs, matching WAV SHA-256 metadata, MP3s and input texts are retained
in the chat's private media workspace for listening. These single laptop renders
do not establish runner performance or naturalness. No speech edits, pause
compression, pitch changes or time stretching were applied.

Local image configuration ID:
`sha256:a612e7893288d8f518eed57aaf20af69a9d07f5e117235db932f61207ae8de43`.
This is not a registry manifest digest. Image download/build inputs passed the
pinned renderer, wheel and14-model-asset hash checks.

The first render reached synthesis but failed saving its evaluation WAV because
container UID0 without DAC-override capability could not write the user-owned
output directory. Running under the caller's UID corrected the failure; no
permission or sandbox control was relaxed. Both corrected renders succeeded.

## Design and rollout

The selected recipe is stock Phonon Bryony, British English, explicit temperature
0.3, Moonshine Voice 0.1.6. Polish retains Edge TTS. News writing still uses Claude.

`docker/Dockerfile.phonon` builds a separate Ubuntu24.04/CPython3.12 image.
Inference wheels are hash-locked separately from digest packages. The unchanged
public renderer and all 14 reviewed model files are SHA-256 checked. Inference
disables downloads. The image contains stock model assets, never private voice
recordings or host configuration. Preserve upstream licences and notices.

Build without replacing the existing image:

```sh
docker build -f docker/Dockerfile.phonon \
  -t dynamicdevices/audionews-digest:phonon-bryony-0.1.6-candidate .
```

The explicit `phonon` provider runs the isolated renderer with the whole digest,
keeps native pacing, verifies the returned voice/temperature and WAV hash, and
encodes MP3 at192kbps. Its `.mp3.tts.json` sidecar records voice/runtime identity
and synthesis timing, without temporary paths. Failure never silently substitutes
another voice. An operator can explicitly select `edge_tts` or `dd_tts` for
recovery; the per-edition Edge voice remains separate from the Bryony name.

Before switching production:

1. Render full existing English and Bella transcripts to unpublished files.
2. Verify words, names, figures, section transitions, naturalness and runtime.
   Human listening is required; ASR alone is not voice-quality acceptance.
3. After Alex accepts the samples, publish a new image tag, verify its registry
   digest, and bind only the generation job to that immutable image digest.
4. Remove the generation job's Qwen-specific automatic preflight override;
   retain existing Qwen endpoints/callers and Polish's Edge implementation.
5. Pass exact-candidate local review and CI, merge, run the existing publishing
   workflow and verify actual MP3s, sidecars and live RSS feeds.

Preloop is paused for this migration by Alex's explicit instruction and signed
scope; local self-review is not independent approval. No runner privilege,
private-directory permission or public-service change is part of this design.

Recovery retains the original Qwen-compatible image and configuration in Git.
Do not overwrite `latest`, delete recovery assets or replace past episodes merely
to demonstrate the new voice. A container build or local sample is not delivery.

Assisted-by: Briar.
