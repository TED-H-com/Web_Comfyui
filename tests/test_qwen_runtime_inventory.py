"""The CPU environment and the reviewed model must describe the same loader."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_qwen_native_runtime_and_inventory():
    pins = json.loads((ROOT / 'webui/production_studio/qwen_asr_lock.json').read_text())
    packages = dict(line.split('==') for line in (ROOT / 'requirements-qwen-asr.lock.txt').read_text().splitlines()
                    if line and not line.startswith('#'))
    assert {'torch', 'transformers'} <= pins['packages'].keys()
    assert packages.items() >= pins['packages'].items()
    assert packages['torch'].endswith('+cpu')
    assert not {'gradio', 'flask', 'orjson', 'pillow', 'qwen-asr'} & packages.keys()
    assert {row['path'] for row in pins['files']} == {
        'chat_template.jinja', 'config.json', 'generation_config.json', 'model.safetensors',
        'processor_config.json', 'tokenizer.json', 'tokenizer_config.json',
    }
    assert all(len(row['sha256']) == 64 and row['bytes'] > 0 for row in pins['files'])
    assert pins['revision'] in (ROOT / 'docs/qwen-asr.md').read_text()
