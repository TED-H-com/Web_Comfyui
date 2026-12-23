"""Release boundary for the unqualified Colab voice lane; no provider I/O."""
VOICE_FEATURES = frozenset({'voice-speak', 'voice-batch', 'voice-clone', 'voxcpm-tts', 'voice-library'})
PREVIEW_NOTE = '試演模式：Colab 語音線路尚未通過驗證，僅限管理員試用。'
ADMIN_ONLY = '試演模式僅限管理員使用'


def description(feature, lane):
    return {'preview': True, 'preview_label': '[Preview]', 'preview_note': PREVIEW_NOTE} if lane == 'colab' and feature in VOICE_FEATURES else {}


def admin_reason(user, feature, lane='colab'):
    return 'preview_admin_only' if description(feature, lane) and (user or {}).get('role') != 'admin' else None


def restrict(snapshot, user, feature, lane='colab'):
    meta = description(feature, lane)
    if not meta: return snapshot
    result = {**snapshot, **meta, 'auto_eligible': False}
    reason = admin_reason(user, feature, lane)
    if reason:
        result.update(eligible=False, reasons=list(dict.fromkeys([*snapshot.get('reasons', []), reason])))
    return result
