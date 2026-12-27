#!/usr/bin/env python3
"""Qualify a pinned CPU ASR runtime using an explicitly supplied local recording.

No installation, network request, GPU use, service restart or speech synthesis.
The runtime receipt is written only after real transcription returns nonempty text.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'webui'))
from production_studio import asr_runtime
from production_studio.media import input_args, probe, run


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python',required=True,type=Path)
    parser.add_argument('--models',required=True,type=Path)
    parser.add_argument('--audio',required=True,type=Path)
    parser.add_argument('--language',choices=('auto','zh','en','ja','ko'),default='auto')
    parser.add_argument('--result',type=Path,help='Optional private JSON evidence path; contains the transcript')
    args=parser.parse_args(argv)
    python=args.python.absolute();models=args.models.absolute();audio=args.audio.absolute()
    if not python.is_file() or not audio.is_file() or not asr_runtime.verified_model(models):
        parser.error('Local interpreter, recording or pinned model files are unavailable')
    meta=probe(audio)
    if not meta['has_audio'] or not .1<=meta['duration']<=90:
        parser.error('Use an existing recording of 0.1 to 90 seconds')
    if args.result and (args.result.exists() or args.result.is_symlink()):
        parser.error('Evidence path already exists; choose a new private path')
    child=ROOT/'webui/production_studio/qwen_asr_runner.py'
    receipt=json.loads(run([str(python),str(child),'--check'],90))
    started=time.monotonic()
    # Disk only; never use /dev/shm, including when the host TMPDIR points there.
    temp_root=Path.home()/'.cache/castle-asr-qualification'
    temp_root.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp_root) as name:
        folder=Path(name)
        pcm=run(['ffmpeg','-v','error','-threads','1',*input_args(audio),'-vn','-ac','1','-ar','16000','-f','f32le','pipe:1'],45)
        (folder/'audio.pcm').write_bytes(pcm)
        request={'pcm':str(folder/'audio.pcm'),'output':str(folder/'result.json'),'weights':str(models),
                 'language':None if args.language=='auto' else args.language}
        (folder/'request.json').write_text(json.dumps(request))
        run([str(python),str(child),str(folder/'request.json')],600)
        result=json.loads((folder/'result.json').read_text())
    if result.get('engine')!='qwen-asr' or result.get('device')!='cpu' or not result.get('transcript','').strip():
        raise ValueError('Real transcription did not return nonempty CPU evidence')
    if result.get('model_revision')!=asr_runtime.specification()['revision'] or result.get('words')!=[] or result.get('timestamps_available') is not False:
        raise ValueError('Unexpected ASR result contract')
    receipt.update(qualified_model_revision=result['model_revision'],qualified_at=time.time(),
                   input_seconds=meta['duration'],elapsed_seconds=round(time.monotonic()-started,3))
    target=python.parent.parent/'castle-qwen-asr-runtime.json'
    temporary=target.with_suffix('.tmp')
    if args.result:
        fd=os.open(args.result,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as stream:
            json.dump({'qualification':receipt,'result':result},stream,ensure_ascii=False,indent=2)
            stream.flush();os.fsync(stream.fileno())
    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(receipt,stream,indent=2);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,target)
    finally:
        temporary.unlink(missing_ok=True)
    print(json.dumps({'status':'QWEN_ASR_QUALIFIED','device':'cpu','word_timestamps':False,
                      'input_seconds':meta['duration'],'elapsed_seconds':receipt['elapsed_seconds']}))
    return 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,subprocess.SubprocessError):
        print('Qwen ASR qualification failed; existing runtime approval was not replaced.',file=sys.stderr)
        raise SystemExit(1) from None
