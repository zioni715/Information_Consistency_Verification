"""Bounded Excel arithmetic subset over upstream cached cells. No eval/exec.
Unsupported functions, external links, missing/shared formulas remain unassessed.
Dependencies use stored values; this is not a workbook recalculation engine.
"""
import ast,re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
REF=re.compile(r"(?:(?:'([^']+)'|([^\s!+*/(),=<>]+))!)?(\$?[A-Z]{1,3}\$?[1-9][0-9]*)(?::(\$?[A-Z]{1,3}\$?[1-9][0-9]*))?")
def number(x):
 if isinstance(x,bool):raise ValueError('boolean_not_numeric')
 s=str(x).strip().replace(',','')
 if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?',s):raise ValueError('not_plain_numeric')
 v=Decimal(s)
 if not v.is_finite():raise ValueError('nonfinite')
 return v

def near(a,b):return abs(a-b)<=max(Decimal('0.000001'),Decimal('0.000000001')*max(abs(a),abs(b)))
def colnum(s):
 n=0
 for c in s:n=n*26+ord(c)-64
 return n
def colstr(n):
 out=''
 while n:n,r=divmod(n-1,26);out=chr(65+r)+out
 return out

def evaluate(formula,lookup,document,sheet):
 if not formula:raise ValueError('no_explicit_formula')
 if len(formula)>4000:raise ValueError('formula_too_long')
 if '[' in formula or ']' in formula:raise ValueError('external_or_structured_reference')
 text=formula.lstrip('=');values={};dependencies=[]
 def get(sh,cell):
  ref=(document,sh,cell.replace('$',''))
  if ref not in lookup:raise ValueError('missing_dependency:'+str(ref))
  c=lookup[ref];v=number(c['value']);dependencies.append({'document':document,'sheet':sh,'cell':ref[2],'value':str(v)})
  return v
 def replace(m):
  sh=m.group(1) or m.group(2) or sheet; start=m.group(3).replace('$','');end=m.group(4)
  if end:
   a=re.fullmatch(r'([A-Z]+)(\d+)',start);b=re.fullmatch(r'([A-Z]+)(\d+)',end.replace('$',''))
   c1,c2=colnum(a[1]),colnum(b[1]);r1,r2=int(a[2]),int(b[2])
   if c1>c2 or r1>r2 or (c2-c1+1)*(r2-r1+1)>5000:raise ValueError('range_not_supported')
   v=[get(sh,colstr(c)+str(r)) for r in range(r1,r2+1) for c in range(c1,c2+1)]
  else:v=get(sh,start)
  k='v'+str(len(values));values[k]=v;return k
 text=REF.sub(replace,text).replace('^','**')
 tree=ast.parse(text,mode='eval')
 if sum(1 for _ in ast.walk(tree))>500:raise ValueError('formula_ast_too_large')
 def calc(n):
  if isinstance(n,ast.Expression):return calc(n.body)
  if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)) and not isinstance(n.value,bool):return number(ast.get_source_segment(text,n))
  if isinstance(n,ast.Name) and n.id in values:return values[n.id]
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
   v=calc(n.operand);return -v if isinstance(n.op,ast.USub) else v
  if isinstance(n,ast.BinOp):
   a,b=calc(n.left),calc(n.right)
   if not isinstance(a,Decimal) or not isinstance(b,Decimal):raise ValueError('range_in_arithmetic')
   if isinstance(n.op,ast.Add):return a+b
   if isinstance(n.op,ast.Sub):return a-b
   if isinstance(n.op,ast.Mult):return a*b
   if isinstance(n.op,ast.Div):return a/b
   if isinstance(n.op,ast.Pow) and b==int(b) and abs(b)<=10:return a**int(b)
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and not n.keywords:
   args=[calc(x) for x in n.args];fn=n.func.id.upper()
   if fn=='ROUND' and len(args)==2 and args[1]==int(args[1]) and abs(args[1])<=12:return args[0].quantize(Decimal(1).scaleb(-int(args[1])),rounding=ROUND_HALF_UP)
   flat=[v for a in args for v in (a if isinstance(a,list) else [a])]
   if fn=='SUM':return sum(flat,Decimal(0))
   if fn=='ABS' and len(flat)==1:return abs(flat[0])
   if fn=='MIN' and flat:return min(flat)
   if fn=='MAX' and flat:return max(flat)
  raise ValueError('unsupported_formula_syntax')
 result=calc(tree)
 if not isinstance(result,Decimal) or not result.is_finite():raise ValueError('nonfinite_or_nonscalar_result')
 return result,dependencies
