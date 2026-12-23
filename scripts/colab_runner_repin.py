#!/usr/bin/env python3
"""Check, approve or restore a Colab runner catalogue without starting a service."""
import argparse
from contextlib import closing
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'webui'),str(ROOT)]
from colab_runner_pins import RUNNER_DIR,mismatches,plain_name
from colab_service import TERMINAL
from compute_parity.contracts import digest,validate_bundle
from compute_parity import measurement_mapping as mapping
from scripts.colab_session_diagnostics import plan,plan_id

DEFAULT_ROOT=Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share').expanduser()/'web-comfyui/colab'

def active(root):
    path=root/'state.sqlite3'
    try:path.lstat()
    except FileNotFoundError:return False
    if path.is_symlink() or not path.is_file():return True
    with closing(sqlite3.connect(path.absolute().as_uri()+'?mode=ro',uri=True)) as db:
        for table,done in [('work_sessions',{'closed'}),('jobs',TERMINAL)]:
            for state, in db.execute('SELECT state FROM '+table):
                if json.loads(state)['phase'] not in done:return True
    return False

def read_catalog(directory):
    if directory.parent.is_symlink() or directory.is_symlink():raise ValueError
    bundles={}
    for path in sorted(directory.iterdir()):
        if path.is_symlink() or not path.is_file() or path.suffix!='.json':raise ValueError
        if path.name=='catalog.json':continue
        bundle=validate_bundle(json.loads(path.read_bytes()))
        if not isinstance(bundle['case_id'],str) or not bundle['case_id']:raise ValueError
        bundles[path.name]=bundle
    index=json.loads((directory/'catalog.json').read_bytes())
    if (set(index)!={'schema_version','materials_sha256','cases'} or index['schema_version']!=1
            or not re.fullmatch('[a-f0-9]{64}',index['materials_sha256']) or not isinstance(index['cases'],list)):
        raise ValueError
    expected={b['case_id']:b['bundle_sha256'] for b in bundles.values()}
    cases=index['cases']
    if (not bundles or len(expected)!=len(bundles) or len(cases)!=len(expected)
            or {c['case_id']:c['bundle_sha256'] for c in cases}!=expected):raise ValueError
    return bundles

def runner_pins(sources,runner_dir):
    if not isinstance(sources,dict):raise ValueError
    # Only the native modules and the shared job entry point run native graphs.
    names=dict.fromkeys(sources)
    for path in sorted(runner_dir.glob('*.py')):
        if path.name in {'__init__.py','h3graph.py','upstream_runtime.py'}:continue
        if path.is_file():names.setdefault(path.name)
    pins={}
    for name in names:
        if not plain_name(name):raise ValueError
        path=runner_dir/name
        if path.is_symlink() or not path.is_file():raise ValueError
        raw=path.read_bytes()
        pins[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    return pins

def repin(bundles,runner_dir):
    result=dict(bundles);links=[]
    for name,old in bundles.items():
        if old.get('runner_sources') is None:continue
        new={**old,'runner_sources':runner_pins(old['runner_sources'],runner_dir)}
        new['bundle_sha256']=digest({k:v for k,v in new.items() if k!='bundle_sha256'})
        if new['bundle_sha256']==old['bundle_sha256']:continue
        result[name]=new
        direct={**mapping.link(old,new),'version':mapping.REPIN_VERSION}
        links.append(direct)
        for source in mapping.sources(old):
            if source!=new['bundle_sha256']:links.append({**direct,'source_bundle':source})
    return result,links

def write_private(path,raw):
    with path.open('xb') as f:
        path.chmod(0o600)
        f.write(raw)

def formatted(value):
    return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()

def build(catalog,stage,original,runner_dir):
    revised,links=repin(original,runner_dir)
    index=(catalog/'catalog.json').read_bytes()
    for name,new in revised.items():
        old=original[name]
        raw=(catalog/name).read_bytes()
        if old!=new:
            previous=old['bundle_sha256'].encode()
            if index.count(previous)!=1:raise ValueError
            index=index.replace(previous,new['bundle_sha256'].encode())
            raw=formatted(new)
        write_private(stage/name,raw)
    write_private(stage/'catalog.json',index)
    staged=read_catalog(stage)
    if staged!=revised:raise ValueError
    covered=set()
    for name,new in staged.items():
        old=original[name]
        if (mismatches(new.get('runner_sources'),runner_dir) or mapping.semantic_digest(new)!=mapping.semantic_digest(old)
                or plan_id(plan(old))!=plan_id(plan(new))):raise ValueError
        if old!=new:
            covered.update((src,new['bundle_sha256']) for src in mapping.sources(new))
    if any((row['source_bundle'],row['target_bundle']) not in covered for row in links):
        print('Warning. Missing measurement links. Existing measurements will have to be taken again.',file=sys.stderr)

def swap(catalog,incoming,label):
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    saved=catalog.with_name('bundles-r29.'+label+'-'+stamp)
    if saved.exists() or saved.is_symlink():raise FileExistsError
    catalog.rename(saved)
    try:incoming.rename(catalog)
    except BaseException:
        saved.rename(catalog)
        raise
    return saved

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',type=Path)
    parser.add_argument('--runner-dir',type=Path,default=RUNNER_DIR)
    parser.add_argument('--colab-root',type=Path,default=None)
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument('--check',action='store_true',help='compare runner pins (default)')
    actions.add_argument('--apply',action='store_true',help='approve runner and save previous catalogue')
    actions.add_argument('--restore',type=Path,metavar='BACKUP_DIR')
    actions.add_argument('--emit-mapping',type=Path,metavar='FILE')
    args=parser.parse_args(argv)
    configured=args.colab_root or os.environ.get('CASTLE_COLAB_ROOT')
    root=Path(configured or DEFAULT_ROOT).expanduser().absolute()
    catalog=(args.catalog or root.parent/'compute-parity/bundles-r29').expanduser().absolute()
    runner_dir=args.runner_dir.expanduser()
    restore_hint=False
    try:
        if args.apply or args.restore:
            try:
                if not configured and not (root/'state.sqlite3').exists():
                    print('Refused. No Colab state at the default location; pass --colab-root.',file=sys.stderr)
                    return 4
                busy=active(root)
            except (OSError,sqlite3.Error,ValueError,KeyError,TypeError):busy=True
            if busy:
                print('Refused. Active Colab work or unreadable state.',file=sys.stderr)
                return 4
        try:catalog.lstat()
        except FileNotFoundError:
            if not args.restore:
                restore_hint=any(catalog.parent.glob('bundles-r29.backup-*'))
                raise
            original=None
        else:original=read_catalog(catalog)
        if args.emit_mapping:
            _,links=repin(original,runner_dir)
            write_private(args.emit_mapping,formatted({'version':1,'links':links}))
            return 0
        if args.restore:
            backup=args.restore.expanduser().absolute()
            if backup.parent!=catalog.parent or not backup.match('bundles-r29.backup-?*'):raise ValueError
            read_catalog(backup)
            if original is None:
                backup.rename(catalog)
                print('Restored',catalog)
            else:print('Replaced',swap(catalog,backup,'replaced'))
        elif args.apply:
            stage=catalog.with_name('bundles-r29.new-'+str(os.getpid()))
            stage.mkdir(mode=0o700)
            try:
                build(catalog,stage,original,runner_dir)
                if active(root):
                    print('Refused. Active Colab work.',file=sys.stderr)
                    return 4
                saved=swap(catalog,stage,'backup')
            finally:
                if stage.exists():shutil.rmtree(stage)
            print('Backup',saved)
            print(shlex.join(['python3',str(Path(__file__).resolve()),'--catalog',str(catalog),'--colab-root',str(root),'--restore',str(saved)]))
        else:
            differs=False
            for name,bundle in original.items():
                if bundle.get('runner_sources') is None:print(name+': no runner pins')
                wrong=mismatches(bundle.get('runner_sources'),runner_dir)
                if wrong:
                    print(name+':',', '.join(wrong))
                    differs=True
            print('MISMATCH' if differs else 'MATCH')
            return 3 if differs else 0
        print('No restart needed')
        return 0
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,sqlite3.Error):
        print('Invalid catalogue or failed runner operation.',file=sys.stderr)
        if restore_hint:print('Catalogue missing. Restore a backup with --restore BACKUP_DIR.',file=sys.stderr)
        return 5 if args.apply or args.restore or args.emit_mapping else 2

if __name__=='__main__':sys.exit(main())
