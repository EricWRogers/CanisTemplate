#!/usr/bin/env python3
"""Exercise native packaging without compiling third-party libraries."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class NativePackageTests(unittest.TestCase):
    def test_settings_are_staged_even_when_gamecode_does_not_relink(self):
        with tempfile.TemporaryDirectory(prefix='canis-package-test-') as temporary:
            root = Path(temporary)
            (root / 'scripts').mkdir()
            shutil.copy2(Path(__file__).with_name('package-native.sh'), root / 'scripts')
            (root / 'project/assets').mkdir(parents=True)
            (root / 'project/assets/example.txt').write_text('asset')
            (root / 'project_settings').mkdir()
            (root / 'project_settings/project.canis').write_text('gameName: Updated title\n')
            (root / 'bin').mkdir()
            cmake = root / 'bin/cmake'
            cmake.write_text('#!/usr/bin/env python3\n'
                'import pathlib, shutil, sys\n'
                'a = sys.argv[1:]\n'
                'if a[:2] == ["-E", "remove_directory"]:\n'
                '    shutil.rmtree(a[2], ignore_errors=True)\n'
                'elif a[:2] == ["-E", "copy_directory"]:\n'
                '    shutil.copytree(a[2], a[3], dirs_exist_ok=True)\n'
                'elif a and a[0] == "--build":\n'
                '    pathlib.Path(a[1], "package").mkdir(parents=True, exist_ok=True)\n')
            cmake.chmod(0o755)
            env = dict(os.environ, PATH=str(root / 'bin') + os.pathsep + os.environ['PATH'], JOBS='1')
            result = subprocess.run(['bash', str(root / 'scripts/package-native.sh')], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            settings = root / 'build-native-release/package/project_settings/project.canis'
            self.assertTrue(settings.is_file(), 'Package must explicitly copy settings, not rely on a relink')
            self.assertEqual(settings.read_text(), 'gameName: Updated title\n')
            self.assertEqual((root / 'build-native-release/package/assets/example.txt').read_text(), 'asset')


if __name__ == '__main__':
    unittest.main()
