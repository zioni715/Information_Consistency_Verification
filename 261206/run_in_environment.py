"""Launch a Python script with an explicit experiment-local environment.

Example: python3 261206/run_in_environment.py s2j 261206/run_extraction.py
"""
import argparse
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument('environment', choices=['s2j', 'sudowoodo', 'SMUTF', 'PALADIN'])
    p.add_argument('script', type=Path)
    p.add_argument('arguments', nargs=argparse.REMAINDER)
    args = p.parse_args()
    script = args.script.resolve()
    if BASE not in script.parents:
        p.error('실행 스크립트는 261206 안에 있어야 합니다.')
    python = BASE / 'environments' / args.environment / 'bin/python'
    if not python.exists():
        p.error('전용 환경 준비가 완료되지 않았습니다.')
    env = dict(os.environ)
    for key in ['PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CONDA_DEFAULT_ENV']:
        env.pop(key, None)
    env.update(PYTHONNOUSERSITE='1', CONDA_PREFIX=str(python.parent.parent),
               CONDA_DEFAULT_ENV=str(python.parent.parent),
               PATH=str(python.parent) + os.pathsep + os.environ.get('PATH', ''),
               XDG_CACHE_HOME=str(BASE / 'cache'),
               HF_HOME=str(BASE / 'cache/huggingface'),
               TORCH_HOME=str(BASE / 'cache/torch'),
               TIKTOKEN_CACHE_DIR=str(BASE / 'cache/tiktoken'))
    os.chdir(BASE)
    os.execve(str(python), [str(python), str(script), *args.arguments], env)


if __name__ == '__main__':
    main()
