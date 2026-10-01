"""Build from pristine APK and configured tools. Never connects to a device."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
from tools.build.config import cfg, ROOT
from tools.build.release import APK_NAME

GENERATORS = [
    'tools.build.rogue_catalog',
    'tools.build.tag_catalog',
    'tools.build.scout_catalog',
    'tools.build.scout_visuals',
    'tools.build.catalog', 'tools.analysis.enemy_stats', 'tools.analysis.encounter_candidates',
    'tools.analysis.export_castle_baseline', 'tools.build.data.segments',
    'tools.build.data.boss_ai', 'tools.build.data.castle_refinements', 'tools.build.data.boss_admission', 'tools.build.data.boss_hp', 'tools.build.data.boss_r21', 'tools.build.data.ui', 'tools.build.data.contract',
    'tools.build.data.scout_ui', 'tools.build.data.tag_filter_ui',
    'tools.build.data.scoring', 'tools.build.data.exits', 'tools.build.data.boss_arena',
    'tools.build.data.castle_entries',
    'tools.build.java', 'tools.build.validate_data', 'tools.build.validate_boss_ai', 'tools.build.validate_refinements',
    'tools.build.validate_sparkly_music', 'tools.build.validate_boss_admission',
    'tools.build.validate_boss_r21', 'tools.build.validate_boss_arena',
    'tools.build.data.rogue', 'tools.build.data.rogue_availability', 'tools.build.data.rogue_ui', 'tools.build.validate_rogue',
    'tools.build.data.rogue_filter_ui',
]

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def run(module):
    print('RUN', module, flush=True)
    env = dict(os.environ, PYTHONUTF8='1', SAOMD_CONFIG=str(cfg.filename))
    result = subprocess.run([sys.executable, '-m', module], cwd=ROOT, env=env, capture_output=True)
    (cfg.reports / (module + '.log')).write_bytes(result.stdout + result.stderr)
    manifest=cfg.reports/'steps.json'
    steps=json.loads(manifest.read_text(encoding='utf8')) if manifest.exists() else []
    steps.append({'module':module,'returncode':result.returncode,
                  'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                  'dirty':bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT))})
    manifest.write_text(json.dumps(steps,indent=2),encoding='utf8')
    if result.returncode:
        print((result.stdout + result.stderr).decode('utf8', errors='replace')[-5000:])
        raise SystemExit(f'{module} failed; see {cfg.reports}')
    print(result.stdout.decode('utf8', errors='replace')[-350:], flush=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=['generate','package','all'], default='all')
    args = parser.parse_args()
    missing = [str(p) for p in cfg.required() if not p.is_file()]
    if missing:
        raise SystemExit('Missing inputs/tools; fix config paths:\n' + '\n'.join(missing))
    if args.phase in ('generate','all') and cfg.work.exists() and any(cfg.work.iterdir()):
        raise SystemExit('Generation requires an empty work directory. Choose a new work/dist in local config; no outputs are automatically deleted.')
    if args.phase in ('package','all'):
        from tools.build.signing_env import load_signing_environment
        if load_signing_environment(cfg):print('Loaded local Windows-user encrypted signing environment',flush=True)
        for key in ('store_password_env','key_password_env'):
            if not os.environ.get(cfg.values[key]):
                raise SystemExit(f'Set signing environment variable {cfg.values[key]} locally; credentials are never committed.')
        if (cfg.dist/APK_NAME).exists():
            raise SystemExit('Candidate already exists; choose a new output directory. Refusing to overwrite.')
    cfg.prepare()
    if args.phase in ('generate','all'):
        report = {'source_commit':subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip(),
                  'source_dirty':bool(subprocess.check_output(['git','status','--porcelain'], cwd=ROOT)),
                  'input_apk_sha256':sha256(cfg.apk), 'python':sys.version,
                  'dependencies':{p:importlib.metadata.version(p) for p in ('flatbuffers','lief','capstone','pyelftools','Pillow')},
                  'device_testing':'NOT RUN'}
        for name, cmd in [('clang',[str(cfg.clang),'--version']),('gcc',[str(cfg.gcc),'--version']),('java',[str(cfg.java),'-version'])]:
            r=subprocess.run(cmd,capture_output=True,check=True)
            report[name]=(r.stdout+r.stderr).decode('utf8',errors='replace').strip()
        (cfg.reports/'provenance.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        for module in GENERATORS:
            run(module)
    if args.phase in ('package','all'):
        run('tools.build.package')
        run('tools.build.audit_abi')
        run('tools.build.validate_scout')
    print('Completed', args.phase, 'reports:', cfg.reports)

if __name__ == '__main__':
    main()
