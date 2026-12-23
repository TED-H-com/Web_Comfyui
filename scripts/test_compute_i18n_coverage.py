"""Compute UI literals and server message tables use the actual offline matcher."""
import ast,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CJK=re.compile(r'[\u3400-\u9fff]')
def literals(source,*,template_parts=False):
    result=[]
    def code(i,closing=False):
        depth=0
        while i<len(source):
            if source.startswith('//',i):
                end=source.find('\n',i);i=len(source) if end<0 else end;continue
            if source.startswith('/*',i):
                end=source.find('*/',i+2);i=len(source) if end<0 else end+2;continue
            ch=source[i]
            if ch in "'\"`":
                tagged=ch=='`' and re.search(r'\b(?:ui|computePhrase)\s*$',source[max(0,i-32):i])
                quote=ch;start=i;i+=1;part=''
                while i<len(source):
                    ch=source[i]
                    if ch=='\\' and i+1<len(source):
                        escaped=source[i+1];part+={'n':'\n','r':'\r','t':'\t'}.get(escaped,escaped);i+=2;continue
                    if ch==quote:
                        if tagged or not template_parts:result.append((part,start))
                        i+=1;break
                    if quote=='`' and source.startswith('${',i):
                        if tagged or not template_parts:result.append((part,start))
                        part='';i=code(i+2,True);start=i;continue
                    part+=ch;i+=1
                continue
            if closing:
                if ch=='{':depth+=1
                elif ch=='}':
                    if depth==0:return i+1
                    depth-=1
            i+=1
        return i
    code(0)
    if template_parts:return [(x.strip(),i) for x,i in result if x.strip()]
    return [(x,i) for x,i in result if CJK.search(x)]
def app_source(root):
    source=(root/'webui/static/app.js').read_text()
    spans=[('function featureReadyForContext(', '\nfunction characterCapabilities('),('function computeActionReason(', '\nfunction renderFeaturePanel('),('function renderMissing(', '\nfunction renderGatedPanel(')]
    out='\n'.join(source[source.index(a):source.index(b,source.index(a))] for a,b in spans)
    # Compute submit outcomes and entry labels, without unrelated generation UI.
    for line in source.splitlines():
        if ('運算任務' in line or 'compute.pending' in line or '已記錄運算請求' in line or 'compute-production-entry' in line or 'text: "多步製作"' in line):out+='\n'+line
    return out

def inventory(root):
    ui={}
    for p in [*sorted((root/'webui/static').glob('compute-*.js')),root/'webui/static/colab.js']:
        for text,offset in literals(p.read_text()):ui.setdefault(text,[]).append(p.name)
    for text,offset in literals(app_source(root)):ui.setdefault(text,[]).append('app.js')
    server={}
    files=[*sorted((root/'webui').glob('compute_*.py')),*sorted((root/'webui/compute_parity').glob('*.py')),root/'webui/colab_service.py',*sorted((root/'webui').glob('hosted_compute*.py')),root/'webui/provider_console.py',root/'webui/colab_inputs.py',root/'scripts/colab_remote/native_contracts.py']
    for p in files:
        tree=ast.parse(p.read_text())
        nodes=[tree] if p.name in {'colab_service.py','provider_console.py'} else ast.walk(tree)
        for node in nodes:
            if (isinstance(node,ast.Module) and p.name in {'colab_service.py','provider_console.py'}) or (isinstance(node,ast.FunctionDef) and node.name=='lane_description'):
                for n in ast.walk(node):
                    if isinstance(n,ast.Constant) and isinstance(n.value,str) and CJK.search(n.value):server.setdefault(n.value,[]).append(p.name)
            if isinstance(node,ast.Dict):
                for value in node.values:
                    for n in ast.walk(value):
                        if isinstance(n,ast.Constant) and isinstance(n.value,str) and CJK.search(n.value):
                            server.setdefault(n.value,[]).append(p.name)
            if isinstance(node,(ast.Assign,ast.AnnAssign)):
                targets=node.targets if isinstance(node,ast.Assign) else [node.target]
                if any(isinstance(t,ast.Name) and ('REASON' in t.id or t.id in {'PREPARING','RECIPE_LABEL'}) for t in targets):
                    for n in ast.walk(node.value):
                        if isinstance(n,ast.Constant) and isinstance(n.value,str) and CJK.search(n.value):server.setdefault(n.value,[]).append(p.name)
    # Warning strings are server-composed from finite supported settings.
    # Evaluate only their expression AST, without importing provider modules.
    from itertools import combinations,product
    for filename,groups in [('compute_autoip.py',[['steps','cfg','batchSize','useDopsd'],['steps','guidance','denoise'],['acceleration']]),('compute_adapters.py',[['negative','batchSize','useDopsd','cfg','steps','guidance','denoise','quality → 124 frames'],['negative','batchSize','useDopsd','cfg','acceleration','quality → 124 frames']])]:
        tree=ast.parse((root/'webui'/filename).read_text())
        for node in ast.walk(tree):
            if not (isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='warnings' and node.func.attr=='append'):continue
            expression=node.args[0]
            if not any(isinstance(n,ast.Constant) and isinstance(n.value,str) and CJK.search(n.value) for n in ast.walk(expression)):continue
            names={n.id for n in ast.walk(expression) if isinstance(n,ast.Name)}
            contexts=[]
            if names=={'removed'}:
                contexts=[{'removed':list(values)} for group in groups for count in range(1,len(group)+1) for values in combinations(group,count)]
            elif names=={'size'}:contexts=[{'size':size} for size in ['1024x1024','1024x768','768x1024','960x540','540x960']]
            elif names=={'override'}:contexts=[{'override':dict(zip(['duration_seconds','resolution','aspect_ratio'],values))} for values in product(range(2,16),['480p','768p','2k'],['16:9','9:16'])]
            elif not names:contexts=[{}]
            else:raise AssertionError(f'Uncovered server warning variables: {names}')
            for context in contexts:
                text=eval(compile(ast.Expression(expression),filename,'eval'),{'__builtins__':{}},context)
                server.setdefault(text,[]).append(filename)
    return ui,server

# No rendered UI is exempt from coverage. Comments/docstrings are not literals.
ALLOW: dict[str,str] = {}


def translated(values,*,exact=False):
    import subprocess
    script = r"""
const fs=require('fs'),vm=require('vm');
global.window=global;global.localStorage={getItem:()=> 'en'};
global.document={body:null,documentElement:{},readyState:'loading',addEventListener(){}};
vm.runInThisContext(fs.readFileSync(process.argv[1],'utf8'));
vm.runInThisContext(fs.readFileSync(process.argv[2],'utf8'));
process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(text=>process.argv[3]==='exact'?WebComfyEnglish[text]:WebComfyI18n.t(text))));
"""
    result=subprocess.run(['node','-e',script,str(ROOT/'webui/static/translations-en.js'),str(ROOT/'webui/static/i18n.js'),'exact' if exact else 'page'],
        input=json.dumps(values),text=True,capture_output=True,check=True,timeout=30)
    return json.loads(result.stdout)


def assert_covered(entries):
    values=sorted(text for text in entries if text not in ALLOW)
    missing=[f'{text!r} ({", ".join(sorted(set(entries[text])))})' for text,value in zip(values,translated(values)) if CJK.search(value)]
    assert not missing, f'{len(missing)} untranslated compute phrases:\n'+'\n'.join(missing)


def test_compute_asset_literals_have_english_entries():
    assert_covered(inventory(ROOT)[0])


def test_compute_server_message_tables_have_english_entries():
    assert_covered(inventory(ROOT)[1])


def test_compute_template_parts_have_dictionary_entries():
    static=ROOT/'webui/static'
    parts={}
    for path in [*sorted(static.glob('compute-*.js')),static/'colab.js',static/'app.js']:
        source=app_source(ROOT) if path.name=='app.js' else path.read_text()
        for part,_ in literals(source,template_parts=True):parts.setdefault(part,path.name)
    assert '請先提供「' in parts and '來源' in parts
    missing=[(part,parts[part]) for part,value in zip(parts,translated(list(parts),exact=True)) if not value or CJK.search(value)]
    assert not missing, f'Untranslated template parts: {missing}'
