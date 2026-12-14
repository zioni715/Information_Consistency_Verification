from pathlib import Path
import json,xlrd
B=Path(__file__).resolve().parents[1];out=B/'commercial_comparison/results/original_files/astra_max_v1'
f=next((B/'Documents').glob('*내역서.XLS'));w=xlrd.open_workbook(str(f));s=w.sheet_by_name('일위대가_산근');rows=[]
for row,needle in [(396,'토사발생'),(479,'토취장')]:
 v=s.cell_value(row-1,0);rows.append({'file':str(f.relative_to(B)),'sheet':s.name,'cell':'A'+str(row),'value':v,'expected_direction_marker':needle,'marker_present':needle in str(v)})
(out/'extra_source_evidence_check.json').write_text(json.dumps({'reader':'xlrd read-only','records':rows,'independent_human_review':False},ensure_ascii=False,indent=2)+'\n')
for r in rows:print(r['cell'],repr(r['value']),r['marker_present'])
