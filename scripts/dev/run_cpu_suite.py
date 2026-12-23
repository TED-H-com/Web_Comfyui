#!/usr/bin/env python3
"""Run the curated CPU manifest in independent disk-backed pytest partitions."""
import argparse
import concurrent.futures
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def disk_root(path):
    path = path.expanduser().resolve()
    mounts = Path('/proc/self/mountinfo')
    if mounts.exists():
        matched = []
        for line in mounts.read_text().splitlines():
            fields, filesystem = line.split(' - ', 1)
            mount = Path(fields.split()[4].replace('\\040', ' ').replace('\\134', '\\'))
            if path.is_relative_to(mount): matched.append((len(mount.parts), filesystem.split()[0]))
        if matched and max(matched)[1] in ('tmpfs', 'ramfs'):
            raise ValueError('pytest temporary root must be on disk, not tmpfs')
    if path == Path('/dev/shm') or Path('/dev/shm') in path.parents:
        raise ValueError('pytest temporary root must be on disk, not /dev/shm')
    return path


def read_manifest(manifest, root):
    entries = [line.split('#', 1)[0].strip() for line in manifest.read_text().splitlines()]
    entries = [entry for entry in entries if entry]
    if not entries or len(entries) != len(set(entries)): raise ValueError('empty or duplicate CPU manifest entries')
    for entry in entries:
        path = (root / entry).resolve()
        if not path.is_relative_to(root) or not path.exists(): raise ValueError('missing or external CPU manifest entry: ' + entry)
    return entries


def expand_entries(entries, root):
    files = []
    for entry in entries:
        path = root / entry
        files.extend(str(p.relative_to(root)) for p in sorted(path.glob('test_*.py'))) if path.is_dir() else files.append(entry)
    if len(files) != len(set(files)): raise ValueError('overlapping CPU manifest entries')
    if not files: raise ValueError('CPU manifest contains no test files')
    return sorted(files)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--partitions', type=int, default=1)
    parser.add_argument('--timeout', type=int, metavar='SECONDS',
                        help='per-partition timeout in seconds (minimum 60, default CPU_SUITE_TIMEOUT_SECONDS or 3600)')
    parser.add_argument('pytest_args', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    extra = args.pytest_args[1:] if args.pytest_args[:1] == ['--'] else args.pytest_args
    if args.partitions < 1: parser.error('--partitions must be positive')
    try: default_timeout = int(os.environ.get('CPU_SUITE_TIMEOUT_SECONDS', '3600'))
    except ValueError: parser.error('CPU_SUITE_TIMEOUT_SECONDS must be an integer')
    if default_timeout < 60: parser.error('CPU_SUITE_TIMEOUT_SECONDS must be at least 60 seconds')
    if args.timeout is None: args.timeout = default_timeout
    if args.timeout < 60: parser.error('--timeout must be at least 60 seconds')
    if any(arg.startswith('--basetemp') or arg in ('-o', '--override-ini') and i + 1 < len(extra) and 'basetemp' in extra[i + 1] for i, arg in enumerate(extra)):
        parser.error('the runner manages --basetemp on disk')
    try:
        files = expand_entries(read_manifest(ROOT / 'scripts/dev/cpu-suite.txt', ROOT), ROOT)
        root = disk_root(Path(os.environ.get('PYTEST_DISK_TMP_ROOT', str(Path.home() / 'agent-work/tmp/pytest'))))
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='cpu-suite-', dir=root) as directory:
            def run(index):
                state = Path(directory) / str(index)
                state.mkdir()
                env = dict(os.environ, TMPDIR=str(state), PYTEST_DISK_TMP_ROOT=str(state), PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(ROOT) + os.pathsep + str(ROOT / 'webui'))
                wrapper = Path.home() / '.local/bin/pytest-disktmp'
                cmd = ['timeout', '--kill-after=10s', f'{args.timeout}s'] + ([str(wrapper)] if wrapper.is_file() else []) + [sys.executable, '-m', 'pytest', '-q', '--tb=short', '-p', 'no:cacheprovider', *extra, '--basetemp=' + str(state / 'bt'), *files[index::args.partitions]]
                try: return subprocess.run(cmd, cwd=ROOT, env=env, timeout=args.timeout + 20).returncode
                except subprocess.TimeoutExpired:
                    print('CPU partition timed out:', index, file=sys.stderr)
                    return 124
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(args.partitions, len(files))) as pool:
                codes = list(pool.map(run, range(min(args.partitions, len(files)))))
        print('SUMMARY CPU files', len(files), 'partitions', len(codes), 'exit codes', codes)
        return 1 if any(codes) else 0
    except (OSError, ValueError) as error:
        print('CPU suite: ' + str(error), file=sys.stderr)
        return 2


if __name__ == '__main__': sys.exit(main())
