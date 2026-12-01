# Phonon image components

The renderer is reused unchanged from agent-skills-exchange/phonon-voice
commit 9d1c31f7e99a99e0ab1bbf6451a479ed04bc1ee5, GPL-3.0-or-later.
Its complete corresponding source is at:
https://github.com/agent-skills-exchange/phonon-voice/tree/9d1c31f7e99a99e0ab1bbf6451a479ed04bc1ee5
The image retains that renderer's licence. AudioNews code remains GPL-3.0.

Moonshine Voice 0.1.6 declares MIT licensing. Gradium's Phonon model,
Mimi decoder and stock voice packages declare Apache-2.0:

- https://huggingface.co/gradium/phonon-31m-en
- https://huggingface.co/gradium/phonon-mimi
- https://huggingface.co/gradium/phonon-voices

The model files are the converted Moonshine CDN assets selected and hashed
during the 28 November 2026 listening evaluation. Their local hashes identify
the tested bytes, not an authenticated upstream release. No personal recordings,
cloned voices, private host configuration or credentials belong in this image.
Other runtime dependencies retain their respective licences.

Retain applicable upstream licence and notice files when distributing the image.
Sources and metadata do not establish ownership of model weights or voices.

Assisted-by: Briar.
