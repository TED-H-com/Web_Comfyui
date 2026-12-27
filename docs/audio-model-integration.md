# Audio model sources and qualification

The public app registers MiniMax-Music3, YuE2 and IndexTTS 2.5 forms. Their guides are derived from the checked-in feature definitions and registered builders. They have no public recorded demo output or verified hardware plan. The static site keeps their generation actions disabled for every hardware profile, including cloud simulation. No hosted provider recipe is supplied for these three models.

| Adapter | Source and dependencies | Pins and validation limits |
| --- | --- | --- |
| MiniMax-Music3 | [music_studio.py](../webui/music_studio.py) builds a local ComfyUI graph using MiniMax music text encoding, latent audio, sampling, tiled audio decoding and SaveAudio. Its three required weight filenames and node classes are listed in the source-derived guide. | Builder defaults were reviewed against official templates version `0.11.66`. Exact model filenames and node input choices are checked, but this adapter does not pin music weight bytes or certify an arbitrary ComfyUI installation. |
| YuE2 | The same module builds a local graph using CheckpointLoaderSimple, YuE2GenerateMusic, latent audio, sampling, audio decoding and SaveAudio. The required checkpoint is `yue2_3b_int8_convrot.safetensors`. | The same template-version and installation limits apply. Static graph tests do not demonstrate generation quality or hardware capacity. |
| IndexTTS 2.5 | [index_tts.py](../webui/index_tts.py), the [isolated worker](../scripts/indextts_worker.py) and the separately installed [ComfyUI node](../comfy_nodes/castle_indextts/__init__.py). Requires Linux bubblewrap, a separate Python environment, the source checkout and all model/cache files. | Source commit `d9e41aac89fd00b3d71497fddb287b7f24613712`; `IndexTeam/IndexTTS-2.5` model revision `c39ce5ba981572cb187443877ff559dfb246ce63`. The [model lock](../webui/index_tts_lock.json) records exact revisions, sizes and SHA-256 values, including w2v-bert, CAMPPlus and BigVGAN dependencies. Source and file validation, offline isolation and worker cleanup are distinct from inference qualification. |

Local text and speech dispatch require matching [machine verification](local-runtimes.md). Installation alone does not enable inference.

This repository distributes adapter source, not these upstream model weights or runtime source checkouts. Its license does not grant redistribution rights for those separate artifacts. Review the licenses at each pinned upstream source before installation or redistribution. The IndexTTS lock requires its upstream `LICENSE` file; hashing that file establishes its identity, not a legal permission or a complete review of dependency terms. Music weight licenses and immutable weight revisions are not established by these adapter tests, so no broader license or reproducibility claim is made.

Completed audio can be downloaded or imported into the local editor. See [local editing](local-editing.md) for runtime and privacy boundaries.
