"""Cloud private model inventory supplements the public-only object_info enums.

Contract: Comfy-Org/ComfyUI_frontend src/platform/assets/services/assetService.ts,
getAssetModels: model category + loader_path (fallback metadata.filename).
Only release-reviewed aliases with exact size and pinned import provenance qualify.
"""
from urllib.parse import urlencode
from compute_parity.model_aliases import resolve

def private_aliases(bundle, graph, transport):
    allowed = set(); records = []
    for model in bundle['models']:
        alias = resolve(bundle, 'comfy_cloud', model['name'])
        if not alias: continue
        name = alias['target_name']
        response = transport.request('GET', '/api/assets?' + urlencode({
            'name_contains': name, 'include_public': 'false', 'limit': 100}))
        rows = response.get('assets') if isinstance(response, dict) else None
        found = isinstance(rows, list) and any(_verified(row, alias) for row in rows[:100])
        records.append({'source_name': model['name'], 'target_name': name, 'bytes': alias['bytes'],
                        'present': found, 'verification': 'provenance_verified' if found else 'missing_or_unverified',
                        'inventory_source': 'private assets; models/loras; loader_path; pinned revision/resolve_url'})
        if found:
            for node in graph.values():
                if node['class_type'] in {'LoraLoader', 'LoraLoaderModelOnly'} and node['inputs'].get('lora_name') == name:
                    allowed.add((node['class_type'], 'lora_name', name))
    return allowed, records


def _verified(row, alias):
    if not isinstance(row, dict):
        return False
    meta, tags = row.get('metadata'), row.get('tags')
    name, proof = alias['target_name'], alias['evidence']
    return (
        isinstance(meta, dict) and isinstance(tags, list)
        and 'models' in tags and 'loras' in tags
        and row.get('name') == name
        and type(row.get('size')) is int and row['size'] == alias['bytes']
        and (row.get('loader_path') or meta.get('filename')) == name
        and meta.get('revision') == proof['revision']
        and meta.get('resolve_url') == proof['url']
    )
