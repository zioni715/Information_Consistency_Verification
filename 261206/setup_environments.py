"""Clone per-module Conda environments and record reproducible package state."""
import json
import os
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONDA = Path('/home/sil-jiwon/anaconda3/bin/conda')


def main():
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    env.pop('PYTHONHOME', None)
    env.update(PYTHONNOUSERSITE='1', CONDA_PKGS_DIRS=str(BASE / 'conda_cache'),
               CONDA_ENVS_PATH=str(BASE / 'environments'),
               XDG_CACHE_HOME=str(BASE / 'cache'))
    states = []
    for name in ['s2j', 'sudowoodo', 'SMUTF', 'PALADIN']:
        source = BASE.parent / '261118/environments' / name
        target = BASE / 'environments' / name
        records = BASE / 'environment_records' / name
        records.mkdir(parents=True, exist_ok=True)
        if not (target / 'conda-meta/history').exists():
            print(f'Cloning {name}', flush=True)
            with (records / 'clone.log').open('w') as log:
                subprocess.run([str(CONDA), 'create', '--yes', '--prefix', str(target),
                                '--clone', str(source)], env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        python = target / 'bin/python'
        if name == 's2j':
            # The copied extraction core replaces the source repository's editable install.
            clean = subprocess.run([str(python), '-m', 'pip', 'uninstall', '--yes', 'schema-to-json'],
                                   env=env, capture_output=True, text=True, check=True)
            (records / 'editable_cleanup.log').write_text(clean.stdout + clean.stderr)
        commands = {
            'conda-explicit.txt': [str(CONDA), 'list', '--prefix', str(target), '--explicit'],
            'environment.yml': [str(CONDA), 'env', 'export', '--prefix', str(target)],
            'pip-freeze.txt': [str(python), '-m', 'pip', 'freeze', '--all'],
            'pip-check.txt': [str(python), '-m', 'pip', 'check'],
            'runtime.json': [str(python), '-c',
                'import sys,site,json; print(json.dumps(dict(executable=sys.executable,prefix=sys.prefix,version=sys.version,path=sys.path,user_site_enabled=site.ENABLE_USER_SITE),indent=2))'],
        }
        codes = {}
        for filename, command in commands.items():
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            (records / filename).write_text(result.stdout)
            if result.stderr:
                (records / (filename + '.stderr')).write_text(result.stderr)
            codes[filename] = result.returncode
        runtime = json.loads((records / 'runtime.json').read_text())
        assert Path(runtime['prefix']).resolve() == target.resolve()
        assert not runtime['user_site_enabled']
        assert not any('/261118/' in p for p in runtime['path'])
        states.append({'module': name, 'prefix': str(target), 'cloned_from': str(source),
                       'check_exit_codes': codes, 'python_path_isolated': True})
        (BASE / 'environment_records/setup_status.json').write_text(json.dumps(states, indent=2))
        print(f'{name}: isolated; pip check exit={codes["pip-check.txt"]}', flush=True)


if __name__ == '__main__':
    main()
