"""Check declared inputs/tools; does not compile, read keys or launch a device."""
import argparse
import os

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',help='Local config JSON; relative paths inside it are project-relative')
    args=parser.parse_args()
    if args.config:os.environ['SAOMD_CONFIG']=args.config
    from tools.build.config import cfg
    missing=[]
    for path in cfg.required():
        ok=path.is_file()
        print(('OK ' if ok else 'MISSING ')+str(path))
        if not ok:missing.append(path)
    print(f'{len(missing)} missing; presence only, not a build or gameplay validation.')
    return bool(missing)

if __name__=='__main__':raise SystemExit(main())
