"""Isolated CPU Qwen ASR child. Accept only server-created local PCM requests."""
import importlib.metadata
import json
import os
from pathlib import Path
import sys


def main():
    os.environ.update(CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='4', MKL_NUM_THREADS='4',
                      HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                      TOKENIZERS_PARALLELISM='false')
    from asr_runtime import specification, verified_model
    import numpy as np
    import torch
    from qwen_asr import Qwen3ASRModel
    pinned = specification()
    packages = {name: importlib.metadata.version(name) for name in pinned['packages']}
    if packages != pinned['packages']:
        raise ValueError('ASR runtime packages differ from the reviewed lock')
    if sys.argv[1:] == ['--check']:
        print(json.dumps({'schema_version': 1, 'packages': packages, 'import_verified': True}))
        return
    spec = json.loads(Path(sys.argv[1]).read_text())
    root = Path(spec['weights'])
    if not root.is_absolute() or not verified_model(root):
        raise ValueError('Installed Qwen ASR checkpoint checksum mismatch')
    memory = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    if int(memory['MemAvailable'].split()[0]) < 16 * 1024 * 1024:
        raise ValueError('Qwen ASR needs 16 GiB available host memory')
    pcm = Path(spec['pcm'])
    if not 1600 * 4 <= pcm.stat().st_size <= 90 * 16000 * 4 or pcm.stat().st_size % 4:
        raise ValueError('ASR input must contain 0.1 to 90 seconds of mono float32 PCM')
    samples = np.fromfile(pcm, dtype='<f4')
    if not np.isfinite(samples).all():
        raise ValueError('Invalid PCM samples')
    languages = {None: None, 'zh': 'Chinese', 'en': 'English', 'ja': 'Japanese', 'ko': 'Korean'}
    language = languages[spec['language']]
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    model = Qwen3ASRModel.from_pretrained(str(root), dtype=torch.float32, device_map='cpu',
                                        attn_implementation='sdpa', local_files_only=True, trust_remote_code=False,
                                        max_inference_batch_size=1, max_new_tokens=2048)
    result = model.transcribe(audio=(samples, 16000), language=language, return_time_stamps=False)
    if len(result) != 1 or not isinstance(result[0].text, str) or len(result[0].text) > 10000:
        raise ValueError('Invalid Qwen ASR result')
    # Qwen transcription without a qualified forced-aligner has no word times.
    Path(spec['output']).write_text(json.dumps({'words': [], 'transcript': result[0].text,
        'model': 'Qwen3-ASR-1.7B', 'model_revision': pinned['revision'],
        'engine': 'qwen-asr', 'engine_version': packages['qwen-asr'], 'device': 'cpu',
        'language': result[0].language, 'timestamps_available': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
