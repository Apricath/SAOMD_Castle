"""One local configuration, with all relative paths based on the project root."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Config:
    def __init__(self, filename=None):
        self.filename = Path(filename or os.environ.get('SAOMD_CONFIG', ROOT / 'config/local.json')).resolve()
        if not self.filename.is_file():
            raise SystemExit(f'Missing local config: {self.filename}; copy config/build.example.json and fill local paths.')
        self.values = json.loads(self.filename.read_text(encoding='utf-8-sig'))
        for key in ('apk', 'scout_banner', 'ndk', 'sdk', 'jdk', 'gcc', 'keystore', 'key_alias', 'build_tools', 'android_platform', 'work', 'dist'):
            if not self.values.get(key):
                raise SystemExit(f'Missing config field: {key}')
        for key in ('apk', 'ndk', 'sdk', 'jdk', 'gcc', 'keystore', 'work', 'dist'):
            p = Path(self.values[key])
            setattr(self, key, (p if p.is_absolute() else ROOT / p).resolve())
        banner = Path(self.values['scout_banner'])
        self.scout_banner = (banner if banner.is_absolute() else ROOT / banner).resolve()
        self.values['scout_banner'] = str(self.scout_banner)
        self.resources = self.work / 'resources'
        self.analysis = self.work / 'analysis'
        self.generated = self.work / 'generated'
        self.reports = self.work / 'reports'
        self.host = self.work / 'host'
        self.java_output = self.work / 'java'
        self.build_tools = self.sdk / 'build-tools' / self.values['build_tools']
        self.android_jar = self.sdk / 'platforms' / self.values['android_platform'] / 'android.jar'
        self.clang = self.ndk / 'toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe'
        self.java = self.jdk / 'bin/java.exe'
        self.javac = self.jdk / 'bin/javac.exe'
        # Outputs must not overlap source/input directories or each other.
        protected = [self.apk, self.keystore, ROOT / 'src', ROOT / 'castle_rebuild', ROOT / 'docs', ROOT / 'tools', ROOT / 'tests']
        for output in (self.work, self.dist):
            if output == ROOT or output in ROOT.parents:
                raise SystemExit('Build outputs cannot contain the project root')
            for p in protected:
                if output == p or output in p.parents or p in output.parents:
                    raise SystemExit(f'Output overlaps protected input/source: {output}')
        if self.work == self.dist or self.work in self.dist.parents or self.dist in self.work.parents:
            raise SystemExit('work and dist must be separate directories')
        extra = self.values.get('python_packages')
        if extra:
            p = Path(extra)
            sys.path.insert(0, str((p if p.is_absolute() else ROOT / p).resolve()))

    def prepare(self):
        for p in (self.resources, self.analysis, self.generated, self.reports, self.host, self.java_output, self.dist):
            p.mkdir(parents=True, exist_ok=True)

    def required(self):
        return [self.apk, self.scout_banner, ROOT / 'src/assets/slay-the-castle/banner.png',
                self.keystore, self.clang, self.gcc, self.java, self.javac,
                self.android_jar, self.build_tools / 'zipalign.exe',
                self.build_tools / 'lib/apksigner.jar', self.build_tools / 'lib/d8.jar']


cfg = Config()
