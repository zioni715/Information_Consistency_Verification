"""Load the root API key in memory and run the unchanged local tag generator."""
import os
import runpy
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE.parent / '.env')
if not os.environ.get('OPENAI_API_KEY'):
    raise RuntimeError('OPENAI_API_KEY is missing')
runpy.run_path(str(BASE / 'modules/smutf/generate_tags.py'), run_name='__main__')
