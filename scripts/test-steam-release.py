#!/usr/bin/env python3
"""Check relocatable Linux libraries, Steam ZIP contents and container dispatch."""
from pathlib import Path
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux packaging and container dispatch')
class SteamReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='canis-steam-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def cmake(self, script):
        path = self.root / 'test.cmake'
        path.write_text('cmake_minimum_required(VERSION 3.25)\n' + script)
        subprocess.run(['cmake', '-P', str(path)], check=True, capture_output=True, text=True)

    @unittest.skipUnless(shutil.which('cc') and shutil.which('patchelf'), 'Needs C compiler and patchelf')
    def test_relocated_plugin_and_zip(self):
        package = self.root / 'Steam package with spaces'
        vendor = self.root / 'vendor'
        package.mkdir(); vendor.mkdir()
        def compile(source, output, *flags):
            subprocess.run(['cc', '-x', 'c', '-', '-o', str(output), *flags],
                           input=source, text=True, check=True)
        compile('int support(void) { return 7; }', vendor / 'libSupport.so',
                '-shared', '-fPIC', '-Wl,-soname,libSupport.so')
        compile('extern int support(void); int game(void) { return support(); }',
                package / 'libGameCode.so', '-shared', '-fPIC', '-L' + str(vendor), '-lSupport',
                '-Wl,-rpath,' + str(vendor))
        compile('#include <dlfcn.h>\nint main(void) { void *h=dlopen("libGameCode.so",RTLD_NOW); '
                'if(!h)return 99; int (*game)(void)=dlsym(h,"game"); return game?game():98; }',
                package / 'test-game', '-ldl', '-Wl,-rpath,$ORIGIN')
        (package / 'assets').mkdir()
        (package / 'assets/example.txt').write_text('game asset')
        (package / 'release.json').write_text('{"platform":"steam"}')
        self.cmake(f'include("{ROOT}/scripts/release/SteamPackage.cmake")\n'
                   f'bundle_steam_linux_dependencies("{package}" test-game)\n'
                   f'steam_release_zip("{package}" test-game "1.2.3-beta" "{self.root}" archive)\n')
        archive = self.root / 'test-game-Linux-v1.2.3-beta.zip'
        with zipfile.ZipFile(archive) as zipped:
            self.assertIn('libSupport.so', zipped.namelist())
            self.assertIn('assets/example.txt', zipped.namelist())
            self.assertTrue(stat.S_IMODE(zipped.getinfo('test-game').external_attr >> 16) & stat.S_IXUSR)
            self.assertFalse(any(name.endswith('.zip') or name.startswith(('libc.so', 'libstdc++.so', 'libgcc_s.so'))
                                 for name in zipped.namelist()))
        moved = self.root / 'Moved depot'
        package.rename(moved)
        shutil.rmtree(vendor)
        environment = dict(os.environ)
        environment.pop('LD_LIBRARY_PATH', None)
        result = subprocess.run([str(moved / 'test-game')], cwd='/', env=environment)
        self.assertEqual(result.returncode, 7)

    def test_container_receives_selected_options_and_scoped_mounts(self):
        source = self.root / 'source'
        release = source / 'scripts/release'
        release.mkdir(parents=True)
        for name in ['SteamLinux.cmake', 'SteamLinux.Containerfile', 'PublishRelease.cmake']:
            shutil.copy2(ROOT / 'scripts/release' / name, release / name)
        entry = source / 'scripts/build-release.cmake'
        entry.write_text(f'cmake_minimum_required(VERSION 3.25)\nset(ROOT "{source}")\n'
                         f'include("{ROOT}/scripts/release/BuildRelease.cmake")\n')
        engine = self.root / 'podman'
        trace = self.root / 'calls.jsonl'
        engine.write_text(f'#!{sys.executable}\n' +
            'import json,sys\nfrom pathlib import Path\n' +
            f'with open({str(trace)!r},"a") as stream: stream.write(json.dumps(sys.argv[1:])+"\\n")\n' +
            'if sys.argv[1]=="run":\n' +
            ' output=Path(next(a.split("=",1)[1] for a in sys.argv if a.startswith("-DOUTPUT=")))\n' +
            ' output.mkdir(); (output/"game.zip").write_bytes(b"fixture"); (output/"release.json").write_text("{}")\n')
        engine.chmod(0o755)
        output = self.root / 'Steam output'
        subprocess.run(['cmake', '-DPLATFORM=steam', '-DCSHARP=OFF', '-DSTEAM_AUDIO=OFF',
                        '-DJOBS=3', '-DSCENE=assets/scenes/default.scene',
                        '-DCONTAINER_ENGINE=' + str(engine), '-DOUTPUT=' + str(output),
                        '-DPROJECT=' + str(ROOT / 'project'), '-P', str(entry)], check=True,
                       capture_output=True, text=True)
        calls = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertEqual([call[0] for call in calls], ['build', 'run'])
        run = calls[1]
        for argument in ['-DPLATFORM=steam', '-DCANIS_STEAM_CONTAINER=ON', '-DCSHARP=OFF',
                         '-DSTEAM_AUDIO=OFF', '-DJOBS=3', '--userns=keep-id']:
            self.assertIn(argument, run)
        self.assertNotIn('/home:/home', run)
        self.assertNotIn('/tmp:/tmp', run)
        self.assertIn(str(source) + ':' + str(source) + ':rw', run)


if __name__ == '__main__':
    unittest.main()
