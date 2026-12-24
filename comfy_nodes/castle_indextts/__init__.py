"""Castle IndexTTS node: isolated pinned runtime, standard ComfyUI AUDIO I/O."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from webui.index_tts import LANGUAGES, run_worker, runtime_readiness, validate_text
from webui.novel_scene_art.gpu_lock import PRODUCTION_GPU_LOCK, SharedGpuLock


class CastleIndexTTS25:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "reference": ("AUDIO",),
            "text": ("STRING", {"multiline": True, "default": ""}),
            "language": (list(LANGUAGES), {"default": "ZH"}),
        }}

    RETURN_TYPES = ("AUDIO",)
    FUNCTION = "speak"
    CATEGORY = "Castle/audio"

    def speak(self, reference, text, language):
        import comfy.model_management as memory
        try:
            return self._execute(reference, text, language)
        except memory.InterruptProcessingException:
            raise
        except Exception:
            raise RuntimeError("IndexTTS 工作失敗；請檢查參考音訊與本機模型狀態") from None

    def _execute(self, reference, text, language):
        import torch
        import torchaudio
        import comfy.model_management as memory
        text, language = validate_text(text, language)
        if not runtime_readiness()["ready"]:
            raise ValueError("IndexTTS 獨立執行環境尚未就緒")
        if not isinstance(reference, dict):
            raise ValueError("IndexTTS 參考聲音格式無效")
        waveform, rate = reference.get("waveform"), reference.get("sample_rate")
        if (not isinstance(waveform, torch.Tensor) or waveform.ndim != 3
                or waveform.shape[0] != 1 or waveform.shape[1] not in (1, 2)
                or type(rate) is not int or not 8000 <= rate <= 96000
                or not .5 <= waveform.shape[2] / rate <= 30 or not torch.isfinite(waveform).all()):
            raise ValueError("IndexTTS 參考聲音須為 0.5–30 秒的單筆音訊")
        root = Path.home() / ".cache/castle-index-tts"
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="job-", dir=root) as raw, SharedGpuLock(PRODUCTION_GPU_LOCK):
            work = Path(raw)
            source, output = work / "reference.wav", work / "output.wav"
            mono = waveform[0].detach().to(device="cpu", dtype=torch.float32).mean(dim=0, keepdim=True)
            torchaudio.save(str(source), mono, rate, encoding="PCM_S", bits_per_sample=16)
            memory.unload_all_models()
            memory.soft_empty_cache()
            run_worker(source, output, text, language, interrupt=memory.throw_exception_if_processing_interrupted)
            audio, sample_rate = torchaudio.load(str(output))
            if (audio.ndim != 2 or audio.shape[0] not in (1, 2) or not 8000 <= sample_rate <= 96000
                    or not .1 <= audio.shape[1] / sample_rate <= 120 or not torch.isfinite(audio).all()):
                raise RuntimeError("IndexTTS 回傳音訊格式無效")
            return ({"waveform": audio.unsqueeze(0), "sample_rate": sample_rate},)


NODE_CLASS_MAPPINGS = {"CastleIndexTTS25": CastleIndexTTS25}
NODE_DISPLAY_NAME_MAPPINGS = {"CastleIndexTTS25": "Castle IndexTTS 2.5"}
