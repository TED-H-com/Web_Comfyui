"""Loopback ComfyUI fixture; no GPU, weights, or external requests."""
from http.server import BaseHTTPRequestHandler
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
import threading
import time
from urllib.parse import urlsplit
from uuid import uuid4

MODEL_OPTIONS = {
    'UNETLoader': ('unet_name', 'z_image_turbo_bf16.safetensors'),
    'CLIPLoader': ('clip_name', 'qwen_3_4b.safetensors'),
    'VAELoader': ('vae_name', 'ae.safetensors'),
}

def write_fixture_asset(root, name):
    # A complete one-byte tensor, structurally valid but not a usable model.
    directory = root / 'models'
    directory.mkdir(parents=True, exist_ok=True)
    header = json.dumps({'sample': {'dtype': 'U8', 'shape': [1], 'data_offsets': [0, 1]}}).encode()
    header = header.ljust((len(header) + 7) // 8 * 8, b' ')
    (directory / name).write_bytes(struct.pack('<Q', len(header)) + header + b'\0')


class FirstImageComfy:
    filename = 'synthetic-first-image.png'

    def __init__(self, root):
        from PIL import Image
        self.root = root
        self.prompts = []
        self.history = {}
        self.lock = threading.Lock()
        data = BytesIO()
        Image.new('RGB', (2, 2), 'blue').save(data, 'PNG')
        self.image_bytes = data.getvalue()

    def handler(self):
        state = self
        node_info = {node: {'input': {'required': {field: [[filename]]}}}
                     for node, (field, filename) in MODEL_OPTIONS.items()}
        node_info.update({node: {} for node in (
            'EmptySD3LatentImage', 'CLIPTextEncode', 'KSampler', 'VAEDecode', 'SaveImage',
        )})

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def send_json(self, value):
                raw = json.dumps(value).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                path = urlsplit(self.path).path
                if path == '/system_stats':
                    return self.send_json({'system': {'comfyui_version': 'test'}, 'devices': []})
                if path == '/queue':
                    return self.send_json({'queue_running': [], 'queue_pending': []})
                visible = {key: value for key, value in node_info.items()
                           if key != 'EmptySD3LatentImage' or not (state.root / 'missing-latent-node').exists()}
                if path == '/object_info':
                    return self.send_json(visible)
                if path.startswith('/object_info/'):
                    node = path.rsplit('/', 1)[1]
                    return self.send_json({node: visible[node]} if node in visible else {})
                if path == '/history' or path.startswith('/history/'):
                    with state.lock:
                        snapshot = state.history.copy()
                    if path != '/history':
                        key = path.rsplit('/', 1)[1]
                        snapshot = {key: snapshot[key]} if key in snapshot else {}
                    return self.send_json(snapshot)
                self.send_error(404)

            def do_POST(self):
                if self.path != '/prompt':
                    return self.send_error(404)
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                prompt_id = str(uuid4())
                with state.lock:
                    state.prompts.append((prompt_id, body))
                self.send_json({'prompt_id': prompt_id, 'number': 1, 'node_errors': {}})

        return Handler

    def finish(self, prompt_id):
        with self.lock:
            [(received_id, body)] = self.prompts
            assert received_id == prompt_id
            output = self.root / 'output'
            output.mkdir(parents=True, exist_ok=True)
            (output / self.filename).write_bytes(self.image_bytes)
            self.history[prompt_id] = {
                'prompt': [1, prompt_id, body['prompt'], body['extra_data'], ['12']],
                'outputs': {'12': {'images': [
                    {'filename': self.filename, 'subfolder': '', 'type': 'output'},
                ]}},
                'status': {'status_str': 'success', 'completed': True,
                           'messages': [['execution_success', {'prompt_id': prompt_id,
                                                              'timestamp': int(time.time() * 1000)}]]},
            }


if __name__ == '__main__':
    # Runs only as pytest's child launcher. Retain production file existence,
    # completeness, node checks and admission; only shrink three size floors.
    repo = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo))
    import run
    run.prepare_environment()
    sys.path.insert(0, str(repo / 'webui'))
    import server
    for _, name in MODEL_OPTIONS.values():
        assert name in server.MODEL_MIN_BYTES and name not in server.MODEL_EXPECTED_BYTES
        server.MODEL_MIN_BYTES[name] = 1
    raise SystemExit(run.main(['--no-env']))
