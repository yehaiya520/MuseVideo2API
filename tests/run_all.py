"""Run the offline regression suite in isolated subprocesses from any directory."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
TESTS = ('reply_test', 'native_layout', 'follow_order', 'switch_test', 'handoff', 'handoff_ui', 'connected_inbox', 'schedules', 'delivery_test', 'documents', 'markdown_editor', 'prompts', 'continuation_test',
         'late_clip', 'ui', 'directions', 'updates', 'deployment', 'restart_service', 'task_sidebar', 'task_copy', 'task_owners', 'task_media',
         'task_load', 'media_resilience',
         'attachment_preview', 'attachment_receipt', 'attachment_order', 'reference_layout', 'preview_nav', 'studio_draft', 'chat_recovery', 'chat_stress', 'stress_parity', 'chat_choices', 'theme', 'mascot', 'voice_input', 'conversation')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', type=Path, default=ROOT/'.local'/'muse2api-main',
                        help='Path to the installed generation service source for reply and queue tests')
    parser.add_argument('--stress', action='store_true',
                        help='Exercise long timelines, dense histories, large option groups and 20,000 stream events')
    options = parser.parse_args()
    engine = options.engine.resolve()
    if not (engine / 'app.py').is_file():
        parser.error('请通过 --engine 指定含 app.py 的生成服务源码目录。')
    env = dict(os.environ, PYTHONUTF8='1')
    env.pop('PYTHONOPTIMIZE', None)
    env['MV_TEST_STRESS']='1' if options.stress else '0'
    env['PYTHONPATH'] = os.pathsep.join(filter(None, (str(ROOT), env.get('PYTHONPATH'))))
    failures = []
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as temp:
        sys.path.insert(0, str(ROOT))
        from continuation_test import synth
        clip = synth(Path(temp)/'test.mp4', size='240x320', seconds=4)
        extra = {'attachment_receipt': [engine], 'reference_layout': [clip], 'preview_nav': [clip], 'deployment': [engine], 'reply_test': [engine], 'switch_test': [engine], 'handoff': [engine], 'studio_draft': [ROOT, clip], 'task_media': [ROOT, clip]}
        groups = [(name, [sys.executable, ROOT/'tests'/(name+'.py'), *extra.get(name, [])])
                  for name in TESTS]
        groups.append(('attachment_mp4', [sys.executable, ROOT/'tests/attachment_preview.py', ROOT, clip]))
        if shutil.which('node'):
            groups.extend((js.name, ['node', '--check', js]) for js in sorted((ROOT/'public').glob('*.js')))
        for name, command in groups:
            t = time.monotonic()
            try:
                result = subprocess.run(command, cwd=ROOT, env=env, timeout=180,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if options.stress and name in ('chat_stress','task_load','stress_parity') and not result.returncode:
                    print(result.stdout.decode('utf-8','replace'),end='')
                if result.returncode:
                    failures.append(name)
                    print(result.stdout.decode('utf-8', 'replace'))
            except subprocess.TimeoutExpired:
                failures.append(name)
                print('Timed out after 180 seconds')
            print('FAIL' if name in failures else 'PASS', name, f'{time.monotonic()-t:.1f}s', flush=True)
    print(f'{len(groups)-len(failures)}/{len(groups)} in {time.monotonic()-start:.1f}s')
    if failures:
        raise SystemExit('Failed: '+', '.join(failures))


if __name__ == '__main__':
    main()
