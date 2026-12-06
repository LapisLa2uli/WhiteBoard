"""Build a load-unpacked MV3 extension with the shared WhiteBoard frontend."""
import argparse
import json
from pathlib import Path
import shutil
import zipfile
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
OUTPUT_FILES=('manifest.json','config.js','background.js','core.js','crawler.js','content.js',
              'ui/index.html','ui/app.js','ui/app.css','ui/logo.png','ui/adapter.js','ui/extension-ui.js')

def build(output, origin='https://shs.blackboardchina.cn'):
    parsed=urlsplit(origin)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ('','/') or parsed.query or parsed.fragment:
        raise ValueError('Use an exact HTTPS school origin.')
    origin=origin.rstrip('/')
    output=Path(output).resolve()
    if output == ROOT or ROOT in output.parents and output.parts[len(ROOT.parts)] not in ('build','dist'):
        raise ValueError('Build into build/ or dist/, not a source directory.')
    output.mkdir(parents=True,exist_ok=True)
    extras=[path.relative_to(output).as_posix() for path in output.rglob('*') if path.is_file() and path.relative_to(output).as_posix() not in OUTPUT_FILES]
    if extras:raise ValueError('Output contains unrelated files; choose a new empty directory.')
    for name in ('background.js','core.js','crawler.js','content.js'):
        shutil.copyfile(ROOT/'extension'/name,output/name)
    manifest=json.loads((ROOT/'extension/manifest.json').read_text())
    manifest['host_permissions']=[origin+'/*']
    manifest['content_scripts'][0]['matches']=[origin+'/*']
    manifest['web_accessible_resources'][0]['matches']=[origin+'/*']
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (output/'config.js').write_text('globalThis.WB_CONFIG=Object.freeze('+json.dumps({'origin':origin,'version':manifest['version']})+');\n')
    ui=output/'ui';ui.mkdir(exist_ok=True)
    for name in ('app.css','logo.png'):shutil.copyfile(ROOT/'static'/name,ui/name)
    source=(ROOT/'static/app.js').read_text(encoding='utf8')
    if source.count('boot();') != 1:raise ValueError('Shared UI boot entry changed; review extension adapter.')
    (ui/'app.js').write_text(source.replace('boot();','/* Booted by extension-ui.js. */'),encoding='utf8')
    html=(ROOT/'static/index.html').read_text(encoding='utf8')
    html=html.replace('<script src="app.js','<script src="adapter.js"></script>\n  <script src="app.js')
    html=html.replace('</body>','  <script src="extension-ui.js"></script>\n</body>')
    (ui/'index.html').write_text(html,encoding='utf8')
    for name in ('adapter.js','extension-ui.js'):shutil.copyfile(ROOT/'extension'/name,ui/name)
    return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'dist/WhiteBoard-extension')
    parser.add_argument('--origin',default='https://shs.blackboardchina.cn')
    args=parser.parse_args();out=build(args.output,args.origin)
    archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as bundle:
        for name in OUTPUT_FILES:bundle.write(out/name,name)
    print('Load unpacked:',out)
    print('Archive:',archive)
