import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock
from contextlib import redirect_stdout

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "h3_character_qualification",
    ROOT / "scripts/minimax_h3/run_character_qualification.py",
)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)

GOLDEN_SPEC = importlib.util.spec_from_file_location(
    "h3_issue_golden_for_character_test",
    ROOT / "scripts/minimax_h3/issue_golden.py",
)
assert GOLDEN_SPEC is not None and GOLDEN_SPEC.loader is not None
golden = importlib.util.module_from_spec(GOLDEN_SPEC)
GOLDEN_SPEC.loader.exec_module(golden)


RUN_ID = "h3-20260814T030000Z-aaaaaaaaaaaa"


class CharacterQualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        key_loader = mock.patch.object(runner, "load_or_create_upload_name_key", return_value=bytes(range(32)), create=True)
        self.key_loader = key_loader.start()
        self.addCleanup(key_loader.stop)
        self.image = self.root / "avatar-source.data"
        Image.new("RGB", (48, 64), (20, 40, 60)).save(self.image, format="PNG")
        os.chmod(self.image, 0o600)

    def build(self, contract="h3.i2v.anime.stock.v1", **changes):
        values = {
            "contract_id": contract,
            "source_path": self.image,
            "create_key": True,
            "prompt": "She waves and says hello.",
            "motion": None,
            "aspect": None,
            "quality": "quality",
            "seed": 42,
            "run_id": RUN_ID,
        }
        values.update(changes)
        return runner.build_contract(**values)

    def test_upload_names_are_keyed_stable_and_hide_asset_hash(self):
        first, _ = self.build()
        again, _ = self.build()
        self.key_loader.return_value = b"b" * 32
        other, _ = self.build()
        self.assertEqual(first["upload_basename"], again["upload_basename"])
        self.assertNotEqual(first["upload_basename"], other["upload_basename"])
        self.assertNotIn(first["source_image"]["sha256"][:32], first["upload_basename"])
        self.assertNotIn(first["source_image"]["sha256"], first["upload_basename"])

    def test_i2v_receipt_inputs_bind_real_source_bytes_without_path_leak(self):
        request, graph = self.build()
        summary = runner.sanitized_summary(request, graph, RUN_ID)
        self.assertEqual(request["visual_class"], "anime")
        self.assertEqual(request["source_image"]["kind"], "source_image")
        self.assertEqual(request["source_image"]["mime"], "image/png")
        self.assertEqual(request["source_image"]["width"], 48)
        self.assertEqual(graph["15"]["class_type"], "LoadImage")
        self.assertEqual(graph["14"]["inputs"]["filename_prefix"], f"Castle/minimax-h3/i2v/{RUN_ID}")
        self.assertNotIn(str(self.image), json.dumps(summary))

    def test_ref2va_uses_ref_family_reference_kind_and_exact_namespace(self):
        request, graph = self.build("h3.ref2va-image.realistic.stock.v1")
        self.assertEqual(request["family"], "ref")
        self.assertEqual(request["visual_class"], "realistic")
        self.assertEqual(request["source_image"]["kind"], "reference_image")
        self.assertEqual(graph["1"]["inputs"]["unet_name"], runner.guarded.native.REF2VA_MODEL)
        self.assertEqual(
            graph["14"]["inputs"]["filename_prefix"],
            f"Castle/minimax-h3/ref2va_image/{RUN_ID}",
        )

    def test_visual_class_options_never_fall_back_between_anime_and_realistic(self):
        with self.assertRaisesRegex(runner.guarded.RunnerError, "Motion or aspect"):
            self.build("h3.i2v.realistic.stock.v1", motion="expressive")
        with self.assertRaisesRegex(runner.guarded.RunnerError, "Motion or aspect"):
            self.build("h3.i2v.anime.stock.v1", motion="presenter")

    def test_graph_contract_digest_is_current_and_class_specific(self):
        anime, _ = self.build("h3.i2v.anime.stock.v1")
        realistic, _ = self.build("h3.i2v.realistic.stock.v1")
        self.assertEqual(
            anime["graph_contract_sha256"],
            runner.graph_contract_sha256("h3.i2v.anime.stock.v1"),
        )
        self.assertNotEqual(anime["graph_contract_sha256"], realistic["graph_contract_sha256"])

    def test_source_must_be_owner_only_regular_and_signature_verified(self):
        os.chmod(self.image, 0o666)
        with self.assertRaisesRegex(runner.guarded.RunnerError, "owner-controlled"):
            self.build()
        os.chmod(self.image, 0o600)
        self.image.write_bytes(b"not an image")
        with self.assertRaisesRegex(runner.guarded.RunnerError, "bytes are invalid"):
            self.build()

    def test_dry_run_is_default_and_has_no_queue_or_receipt_side_effect(self):
        with mock.patch.object(runner.guarded, "_new_run_id", return_value=RUN_ID), mock.patch.object(
            runner, "_queue"
        ) as queue:
            with redirect_stdout(io.StringIO()):
                code = runner.run([
                    "--contract", "h3.i2v.anime.stock.v1",
                    "--source-image", str(self.image), "--prompt", "hello",
                ])
        self.assertEqual(code, 0)
        queue.assert_not_called()
        self.assertFalse((self.root / "receipts").exists())

    def test_gpu_queue_command_disables_idle_free_hook(self):
        command = runner._gpu_queue_command(
            self.root / "gpu_queue.py", self.root / "spec.json"
        )
        separator = command.index("--")
        comfy_url = command.index("--comfy-url")
        self.assertLess(comfy_url, separator)
        self.assertEqual(command[comfy_url + 1], "")

    def test_queue_ctrl_c_relays_owner_cancel_without_killing_wrapper(self):
        state = self.root / "state"
        state.mkdir(mode=0o700)
        queue_script = self.root / "gpu_queue.py"
        queue_script.write_text("# test\n")
        prompt_id = "00000000-0000-4000-8000-000000000001"
        spec = {"run_id": RUN_ID, "prompt_id": prompt_id}
        captured: dict[str, object] = {}

        class Process:
            returncode: int | None = None

            def __init__(self) -> None:
                self.polls = 0

            def poll(self) -> int | None:
                self.polls += 1
                if self.polls >= 3:
                    self.returncode = 2
                return self.returncode

        process = Process()

        def popen(command: list[str], **kwargs: object) -> Process:
            spec_path = Path(command[-1])
            stored = json.loads(spec_path.read_text())
            captured["cancel_path"] = Path(stored["cancel_file"])
            captured["environment"] = kwargs["env"]
            self.assertNotIn("She waves", " ".join(command))
            return process

        sleeps = [0]

        def sleep(_seconds: float) -> None:
            sleeps[0] += 1
            if sleeps[0] == 1:
                raise KeyboardInterrupt

        def settle(_base_url: str, **_kwargs: object) -> None:
            cancel_path = captured["cancel_path"]
            assert isinstance(cancel_path, Path)
            self.assertTrue(cancel_path.exists())
            self.assertEqual(stat.S_IMODE(cancel_path.stat().st_mode), 0o600)

        with (
            mock.patch.object(runner.subprocess, "Popen", side_effect=popen),
            mock.patch.object(runner.guarded, "_worker_environment", return_value={}),
            mock.patch.object(runner.time, "sleep", side_effect=sleep),
            mock.patch.object(
                runner.guarded, "cancel_owned_prompt", return_value="not_found"
            ),
            mock.patch.object(
                runner.guarded, "wait_for_comfy_queue_idle", side_effect=settle
            ),
        ):
            with self.assertRaises(runner.guarded.RunnerError) as raised:
                runner._queue(spec, state_root=state, queue_script=queue_script)

        self.assertEqual(raised.exception.code, "worker_failed")
        environment = captured["environment"]
        self.assertNotIn("CASTLE_H3_WORKER_TOKEN", environment)
        self.assertNotIn("CASTLE_H3_WORKER_STATE_ROOT", environment)
        self.assertFalse(captured["cancel_path"].exists())

    def test_execute_prepares_exact_private_worker_contract(self):
        state = self.root / "state"
        comfy = self.root / "comfy"
        (comfy / "models").mkdir(parents=True)
        (comfy / "output").mkdir()
        authorization = self.root / "authorization.json"
        authorization.write_text("{}")
        os.chmod(authorization, 0o600)
        captured = {}

        def fake_queue(spec, **kwargs):
            captured.update(spec)
            return 0

        with mock.patch.object(runner.guarded, "_new_run_id", return_value=RUN_ID), mock.patch.object(
            runner.guarded, "_safe_queue_script", return_value=self.root / "gpu_queue.py"
        ), mock.patch.object(runner, "_queue", side_effect=fake_queue):
            with redirect_stdout(io.StringIO()):
                code = runner.run([
                    "--execute", "--contract", "h3.ref2va-image.anime.stock.v1",
                    "--source-image", str(self.image), "--prompt", "hello",
                    "--state-dir", str(state), "--comfy-dir", str(comfy),
                    "--authorization-record", str(authorization),
                ])
        self.assertEqual(code, 0)
        self.assertEqual(
            set(captured),
            runner.SPEC_KEYS - {"worker_hmac_sha256", "cancel_file"},
        )
        self.assertEqual(captured["contract_id"], "h3.ref2va-image.anime.stock.v1")
        self.assertEqual(captured["source_image"]["kind"], "reference_image")

    def test_worker_receipt_is_directly_accepted_by_golden_issuer(self):
        state = self.root / "state"
        state.mkdir(mode=0o700)
        pending = state / "pending-character"
        pending.mkdir(mode=0o700)
        comfy = self.root / "comfy"
        input_root = comfy / "input"
        output_root = comfy / "output"
        models = comfy / "models"
        for folder in (input_root, output_root, models):
            folder.mkdir(parents=True, exist_ok=True)
        authorization = self.root / "authorization.json"
        authorization.write_text("{}")
        os.chmod(authorization, 0o600)
        request, graph = self.build()
        output_folder = output_root / "Castle/minimax-h3/i2v"
        output_folder.mkdir(parents=True)
        output = output_folder / f"{RUN_ID}_00001_.mp4"
        output.write_bytes(b"qualified-character-video")
        prompt_id = "00000000-0000-4000-8000-000000000001"
        spec = {
            "schema_version": runner.SPEC_SCHEMA, "run_id": RUN_ID,
            "created_at": "2026-08-13T03:00:00Z", "deadline_epoch": 9_999_999_999.0,
            "contract_id": request["contract_id"], "prompt": request["prompt"],
            "motion": request["motion"], "aspect": request["aspect"],
            "quality": request["quality"], "seed": request["seed"],
            "source_path": request["source_path"], "source_image": request["source_image"],
            "upload_basename": request["upload_basename"], "graph": graph,
            "graph_sha256": runner.hashlib.sha256(runner._canonical(graph)).hexdigest(),
            "prompt_id": prompt_id, "comfy_dir": str(comfy), "models_dir": str(models),
            "output_dir": str(output_root), "authorization_record": str(authorization),
            "state_root": str(state),
            "cancel_file": str(pending / f"{RUN_ID}.cancel"),
        }
        token = "a" * 64
        spec["worker_hmac_sha256"] = runner.guarded._worker_spec_hmac(spec, token)
        spec_path = pending / f"{RUN_ID}.json"
        runner.guarded._write_exclusive_json(spec_path, spec)
        probe = {
            "container": "mp4", "duration_seconds": 5.167,
            "width": 768, "height": 1344, "fps": 24.0,
            "video_codec": "h264", "audio_codec": "aac",
            "video_streams": 1, "audio_streams": 1,
        }
        decision = mock.Mock(authorized=True)
        environment = {
            "CASTLE_H3_CHARACTER_WORKER_TOKEN": token,
            "CASTLE_H3_CHARACTER_STATE_ROOT": str(state),
        }
        cleanup_evidence = runner.guarded.release_comfy_memory(
            runner.guarded.DEFAULT_COMFY_URL,
            requester=lambda _url: None,
        )
        with mock.patch.dict(os.environ, environment, clear=False), mock.patch.object(
            runner, "evaluate_local_inference_authorization", return_value=decision
        ), mock.patch.object(
            runner.guarded, "require_no_incomplete_model_downloads"
        ), mock.patch.object(
            runner.guarded, "verify_pinned_models", return_value=(1, 2, 3, 4)
        ), mock.patch.object(
            runner.guarded, "verify_loopback_listener"
        ), mock.patch.object(
            runner.guarded, "verify_comfy_runtime_contract"
        ), mock.patch.object(
            runner.guarded, "verify_object_info"
        ), mock.patch.object(
            runner.guarded, "require_queue_idle"
        ), mock.patch.object(
            runner.guarded, "require_memory_headroom"
        ), mock.patch.object(
            runner.guarded, "read_gpu_snapshot",
            return_value=runner.guarded.GpuSnapshot(free_mib=30_000, utilization_percent=0)
        ), mock.patch.object(
            runner.guarded, "request_json", return_value={}
        ), mock.patch.object(
            runner.guarded, "submit_prompt", return_value=prompt_id
        ), mock.patch.object(
            runner.guarded, "wait_for_history", return_value={}
        ), mock.patch.object(
            runner.guarded, "wait_for_comfy_queue_idle"
        ), mock.patch.object(
            runner.provider_graph, "bind_output", return_value=output
        ), mock.patch.object(
            runner.guarded, "probe_output", return_value=probe
        ), mock.patch.object(
            runner.guarded,
            "release_comfy_memory",
            return_value=cleanup_evidence,
        ) as cleanup:
            self.assertEqual(runner._worker(spec_path), 0)
            self.assertNotIn("CASTLE_H3_CHARACTER_WORKER_TOKEN", os.environ)
            self.assertNotIn("CASTLE_H3_CHARACTER_STATE_ROOT", os.environ)
            self.assertFalse(spec_path.exists())
        cleanup.assert_called_once_with(runner.guarded.DEFAULT_COMFY_URL)

        raw_receipt = json.loads((state / "receipts" / f"{RUN_ID}.json").read_text())
        self.assertEqual(raw_receipt["status"], "completed", raw_receipt)
        self.assertEqual(set(raw_receipt), {
            "schema_version", "run_id", "mode", "status", "error_code", "created_at",
            "finished_at", "profile", "resolution", "frames", "fps", "seed",
            "prompt_sha256", "graph_sha256", "prompt_id", "authorization",
            "models_verified", "model_manifest", "output", "contract_id", "visual_class",
            "graph_contract_sha256", "source_image", "memory_cleanup",
        }, raw_receipt)
        self.assertEqual(
            [raw_receipt["schema_version"], raw_receipt["run_id"], raw_receipt["mode"],
             raw_receipt["error_code"], raw_receipt["authorization"], raw_receipt["models_verified"]],
            [2, RUN_ID, "i2v", None, "authorized", 4], raw_receipt,
        )
        receipt = golden.validate_qualification(
            RUN_ID, contract_id=request["contract_id"],
            state_root=state, output_root=output_root,
        )
        self.assertEqual(receipt["schema_version"], 2)
        self.assertEqual(receipt["memory_cleanup"]["status"], "accepted")
        self.assertEqual(receipt["source_image"], request["source_image"])
        self.assertEqual(receipt["output"]["sha256"], runner.hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
