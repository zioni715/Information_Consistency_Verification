"""SQLite transport and result collection; original PALADIN BFS/DFS logic retained."""
import importlib.util,sqlite3,json,time
from pathlib import Path
from formula_subset import number,near
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('paladin_test1',P/'source/PALADIN.py');engine=importlib.util.module_from_spec(spec);spec.loader.exec_module(engine)
class SQLiteSource(engine.DataSource):
 def __init__(self,path):self.path=path;super().__init__()
 def _get_connection(self):
  db=sqlite3.connect('file:'+str(self.path)+'?mode=ro',uri=True)
  db.create_function('decimal_near',2,lambda a,b:0 if a is None or b is None else int(near(number(a),number(b))))
  return db
 def query(self,sql):return {r[0] for r in self.connection.execute(sql)}
 def close(self):self.connection.close()
def run(db,tree,population_query,strategy):
 source=SQLiteSource(db);observations=[]
 def observe(name,pop,valid,invalid):observations.append({'node':name,'population':sorted(pop),'valid':sorted(valid),'invalid':sorted(invalid)})
 engine.observer=observe;t=time.perf_counter()
 try:engine.TraversalStrategy[strategy].traverse(tree,source.query(population_query),source)
 finally:source.close();engine.observer=None
 return {'strategy':strategy,'seconds':time.perf_counter()-t,'nodes':observations}
def leaf(name):return {'name':name,'target':'','validation':'','left':None,'right':None}
def gate(name,table,predicate,left,right):return {'name':name,'target':'','validation':f'SELECT id FROM {table} WHERE {predicate}','left':left,'right':right}
