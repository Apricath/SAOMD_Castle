"""Generate Castle resources with explicit, unambiguous module dependencies."""
from tools.build.config import cfg
from tools.build.data.base_stages import build
from tools.build.data.routes import restore
from tools.build.data.encounters import reconstruct

def main():
    build(cfg.resources, merge_runs=False)
    restore()
    reconstruct()
    from tools.build.data import help_text

if __name__ == '__main__':
    main()
