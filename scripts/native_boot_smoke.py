#!/usr/bin/env python3
"""Isolated, two-boot smoke test; never a gameplay qualification receipt."""
import argparse
import hashlib
import json
import pathlib
import queue
import re
import shutil
import subprocess
import threading
import time

DONE = re.compile(r'Done \([^)]+\)!')
IE2 = 'Loading bundled InfinityExpansion2 2.0.23'
FAIL = re.compile(
    r'Error occurred while (?:enabling|disabling)|Could not load .*Slimefun|'
    r'ExceptionInInitializerError|NoClassDefFoundError|UnsupportedClassVersionError|'
    r'Failed to (?:start|load) the minecraft server|'
    r'InfinityExpansion2 cleanup failed|'
    r'(?:IllegalStateException|UnsupportedOperationException).*'
    r'(?:region|thread|scheduler)|'
    r'(?i:slimefun).*?(?:\bERROR\b|\bSEVERE\b)|'
    r'\[(?:[^]]*/)?(?:ERROR|SEVERE)\].*?(?i:slimefun|infinityexpansion2)'
)

def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def boot(root, server, logfile, timeout):
    lines = queue.Queue()
    result = {'ready': False, 'ie2_start_seen': False, 'errors': [],
              'exit_code': None, 'stopped_cleanly': False}
    with logfile.open('w', encoding='utf-8') as log:
        proc = subprocess.Popen(
            ['java', '-Xms1G', '-Xmx3G', '-jar', str(server), 'nogui'],
            cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding='utf-8',
            errors='replace', bufsize=1,
        )
        def drain():
            for line in proc.stdout:
                log.write(line)
                log.flush()
                lines.put(line)
            lines.put(None)
        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        def observe(line):
            if IE2 in line:
                result['ie2_start_seen'] = True
            if DONE.search(line):
                result['ready'] = True
            if FAIL.search(line):
                result['errors'].append(line.strip())
        try:
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                try:
                    line = lines.get(timeout=1)
                except queue.Empty:
                    continue
                if line is None:
                    break
                observe(line)
                if result['ready']:
                    break
            if result['ready'] and proc.poll() is None:
                # Allow late registry callbacks to execute before graceful shutdown.
                settle = time.monotonic() + 15
                while time.monotonic() < settle:
                    try:
                        line = lines.get(timeout=1)
                    except queue.Empty:
                        continue
                    if line is None:
                        break
                    observe(line)
                if proc.poll() is None:
                    proc.stdin.write('stop\n')
                    proc.stdin.flush()
                    try:
                        proc.wait(timeout=120)
                        result['stopped_cleanly'] = proc.returncode == 0
                    except subprocess.TimeoutExpired:
                        result['errors'].append('Graceful stop timed out')
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            reader.join(timeout=10)
            while not lines.empty():
                line = lines.get_nowait()
                if line is not None:
                    observe(line)
            result['exit_code'] = proc.returncode
            proc.stdin.close()
            proc.stdout.close()
    return result

def passed(result):
    return (result['ready'] and result['ie2_start_seen']
            and result['stopped_cleanly'] and result['exit_code'] == 0
            and not result['errors'])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', type=pathlib.Path, required=True)
    parser.add_argument('--plugin', type=pathlib.Path, required=True)
    parser.add_argument('--root', type=pathlib.Path, required=True)
    parser.add_argument('--evidence', type=pathlib.Path, required=True)
    parser.add_argument('--platform', choices=('paper', 'purpur', 'folia'), required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--timeout', type=int, default=360)
    args = parser.parse_args()
    root, evidence = args.root.resolve(), args.evidence.resolve()
    # Refuse existing worlds or plugin data; only this run's second boot reuses them.
    root.mkdir(parents=True, exist_ok=False)
    evidence.mkdir(parents=True, exist_ok=True)
    server, plugin = args.server.resolve(), args.plugin.resolve()
    receipt = {'scope': 'boot/restart smoke only, no gameplay or anti-dupe qualification',
               'platform': args.platform, 'unified_commit': args.commit,
               'server_sha256': sha256(server), 'plugin_sha256': sha256(plugin),
               'rounds': [], 'passed': False}
    try:
        (root / 'plugins').mkdir()
        shutil.copyfile(plugin, root / 'plugins' / 'SlimefunUnified.jar')
        (root / 'eula.txt').write_text('eula=true\n')
        (root / 'server.properties').write_text(
            'server-ip=127.0.0.1\nserver-port=25565\nonline-mode=true\n'
            'level-name=unified-smoke-world\nlevel-seed=262603\n'
            'view-distance=3\nsimulation-distance=3\nspawn-protection=0\n'
            'enable-query=false\nenable-rcon=false\nmax-players=1\n')
        level = root / 'unified-smoke-world' / 'level.dat'
        uid = root / 'unified-smoke-world' / 'uid.dat'
        world_uid = None
        for number in (1, 2):
            result = boot(root, server, evidence / f'boot-{number}.log', args.timeout)
            result['level_dat_exists'] = level.is_file() and level.stat().st_size > 0
            current_uid = sha256(uid) if uid.is_file() else None
            result['world_uid_sha256'] = current_uid
            receipt['rounds'].append(result)
            if not passed(result) or not result['level_dat_exists']:
                raise RuntimeError(f'Boot {number} did not pass; inspect saved log')
            if number == 1:
                world_uid = current_uid
            elif not world_uid or current_uid != world_uid:
                raise RuntimeError('World UID missing or changed on restart')
        receipt['passed'] = True
    finally:
        (evidence / 'smoke-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')

if __name__ == '__main__':
    main()
