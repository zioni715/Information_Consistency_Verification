"""Apply same scoring rules to original-file input, without changing JSON baseline."""
import importlib.util
from pathlib import Path
p=Path(__file__).with_name('score_astra.py')
spec=importlib.util.spec_from_file_location('scoring',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.OUT=m.P/'results/original_files/astra_max_v1'
if __name__=='__main__':m.main()
