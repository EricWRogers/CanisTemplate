#!/usr/bin/env python3
"""Release packaging contracts; native compilation and runtime smoke tests run separately."""
import argparse
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('release', Path(__file__).with_name('build-release.py'))
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='canis-release-tests-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'source project'
        self.assets = self.root / 'project/assets'
        self.assets.mkdir(parents=True)
        (self.assets / 'Main scene.scene').write_text('Entities: []\n')
        (self.assets / 'Main scene.scene.meta').write_text('UUID: 123\n')
        (self.assets / 'Prefab.scene').write_text('Entities: []\n')
        (self.assets / 'script.cs').write_text('class Script {}')
        (self.assets / 'script.cs.meta').write_text('UUID: 456')
        (self.assets / 'texture.png').write_bytes(b'png')
        self.settings = self.root / 'project/project_settings/project.canis'
        self.settings.parent.mkdir()
        self.original = 'executableName: test-game\neditor: true\nlaunchScene: 987\nvolume: 0.75\n'
        self.settings.write_text(self.original)
        (self.settings.parent / 'input.canis').write_text('maps: []')
        (self.settings.parent / 'editor.conf').write_text('editor-only preferences')
        # Deliberately stale canonical settings: editor-saved project settings win.
        (self.root / 'project_settings').mkdir()
        (self.root / 'project_settings/project.canis').write_text('executableName: wrong\n')
        self.output = Path(self.temp.name) / "output space ' $()"
        self.options = argparse.Namespace(output=self.output, scene='assets/Main scene.scene',
            platform='desktop', csharp=True, steam_audio=True, development=False, jobs=2)
        self.runtime = self.root / 'fake-runtime'
        self.runtime.mkdir()
        self.executable = 'test-game' + ('.exe' if release.os.name == 'nt' else '')
        (self.runtime / self.executable).write_bytes(b'executable')
        (self.runtime / 'libGameCode.so').write_bytes(b'library')
        (self.runtime / 'test-game.pdb').write_bytes(b'debug symbols')
        (self.runtime / 'licenses').mkdir()
        (self.runtime / 'licenses/sdk.txt').write_text('SDK license')

    def validate(self):
        return release.validate(self.root, self.options.output.resolve(), self.options.scene,
                                self.options.platform, self.options.csharp)

    def fake_export(self, package, executable, scene, root):
        self.assertEqual(executable, self.executable)
        self.assertEqual((package / 'assets/script.cs').read_text(), 'class Script {}')
        (package / 'managed').mkdir()
        (package / 'managed/player.json').write_text('{}')
        (package / 'managed/Game.Runtime.dll').write_bytes(b'managed')

    def test_package_is_relocatable_and_sources_untouched(self):
        with patch.object(release, 'configure_native', return_value=self.runtime), patch.object(release, 'export_managed', side_effect=self.fake_export):
            release.build(self.options, self.root)
        self.assertTrue((self.output / self.executable).exists())
        self.assertTrue((self.output / 'libGameCode.so').exists())
        self.assertTrue((self.output / 'managed/Game.Runtime.dll').exists())
        self.assertTrue((self.output / 'assets/texture.png').exists())
        self.assertTrue((self.output / 'assets/Prefab.scene').exists())
        self.assertTrue((self.output / 'licenses/sdk.txt').exists())
        self.assertFalse((self.output / 'test-game.pdb').exists())
        self.assertFalse((self.output / 'assets/script.cs').exists())
        self.assertFalse((self.output / 'assets/script.cs.meta').exists())
        self.assertTrue((self.assets / 'script.cs').exists())
        self.assertEqual(self.settings.read_text(), self.original)
        config = (self.output / 'project_settings/project.canis').read_text()
        self.assertIn('launchScene: 123', config)
        self.assertIn('editor: false', config)
        self.assertIn('volume: 0.75', config)
        self.assertTrue((self.output / 'project_settings/input.canis').is_file())
        self.assertFalse((self.output / 'project_settings/editor.conf').exists())
        self.assertEqual(json.loads((self.output / 'release.json').read_text())['platform'], 'desktop')
        if release.os.name != 'nt':
            self.assertIn("'assets/Main scene.scene'", (self.output / 'play.sh').read_text())
            self.assertNotIn('--vr', (self.output / 'play.sh').read_text())

    def test_existing_files_never_overwritten(self):
        self.output.mkdir()
        keep = self.output / 'keep.txt'
        keep.write_text('keep')
        with self.assertRaisesRegex(ValueError, 'empty output'):
            self.validate()
        self.assertEqual(keep.read_text(), 'keep')

    def test_empty_folder_accepted(self):
        self.output.mkdir()
        self.validate()
        staging = self.root / 'staging'
        staging.mkdir()
        (staging / 'new').write_text('new')
        release.publish(staging, self.output)
        self.assertTrue((self.output / 'new').exists())

    def test_publish_rechecks_destination(self):
        self.output.mkdir()
        self.validate()
        (self.output / 'appeared-during-build').write_text('preserve')
        with self.assertRaises(OSError):
            release.publish(self.runtime, self.output)
        self.assertEqual((self.output / 'appeared-during-build').read_text(), 'preserve')

    def test_source_and_cache_destinations_rejected(self):
        for path in (self.root, self.root.parent, self.assets / 'new', self.root / 'canis/new', self.root / 'build/new', self.root / 'build-web-release/new'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.options.output = path
                self.validate()

    def test_scene_cannot_escape_assets(self):
        for scene in ('../elsewhere.scene', 'assets/../Main.scene', '/tmp/Main.scene'):
            self.options.scene = scene
            with self.assertRaisesRegex(ValueError, 'Startup scene'):
                self.validate()

    def test_csharp_scene_requires_host(self):
        (self.assets / 'Main scene.scene').write_text('Canis::ManagedScripts: []')
        self.options.csharp = False
        with self.assertRaisesRegex(ValueError, 'Enable C#'):
            self.validate()

    def test_standalone_vr_is_explicitly_unsupported(self):
        self.options.platform = 'vr'
        with self.assertRaisesRegex(ValueError, 'Quest/Android'):
            self.validate()
        self.assertFalse(self.output.exists())

    def test_failed_build_never_publishes(self):
        with patch.object(release, 'configure_native', side_effect=ValueError('compiler error')):
            with self.assertRaisesRegex(ValueError, 'compiler error'):
                release.build(self.options, self.root)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.settings.read_text(), self.original)

    def test_only_one_release_build_owns_cache(self):
        with release.build_lock(self.root / 'cache'):
            with self.assertRaisesRegex(ValueError, 'Another release'):
                with release.build_lock(self.root / 'cache'):
                    self.fail('Concurrent build acquired the cache')
        with release.build_lock(self.root / 'cache'):
            pass

    def test_desktop_vr_launcher(self):
        self.options.platform = 'desktop-vr'
        release.launchers(self.runtime, self.executable, self.options)
        filename = 'play.cmd' if release.os.name == 'nt' else 'play.sh'
        self.assertIn('--vr', (self.runtime / filename).read_text())

    def test_open_project_assets_and_settings_are_used(self):
        import shutil
        project = Path(self.temp.name) / 'different open project'
        shutil.copytree(self.root / 'project', project)
        (project / 'assets/open-project.txt').write_text('only in the open project')
        (project / 'project_settings/project.canis').write_text(self.original.replace('0.75', '0.25'))
        self.options.project = project
        with patch.object(release, 'configure_native', return_value=self.runtime), patch.object(release, 'export_managed', side_effect=self.fake_export):
            release.build(self.options, self.root)
        self.assertTrue((self.output / 'assets/open-project.txt').is_file())
        self.assertIn('volume: 0.25', (self.output / 'project_settings/project.canis').read_text())
        self.assertEqual(self.settings.read_text(), self.original)

    def test_development_build_keeps_symbols(self):
        self.options.development = True
        with patch.object(release, 'configure_native', return_value=self.runtime), patch.object(release, 'export_managed', side_effect=self.fake_export):
            release.build(self.options, self.root)
        self.assertTrue((self.output / 'test-game.pdb').is_file())

    def test_web_without_csharp_skips_native_and_packages_selected_settings(self):
        self.options.platform = 'web'
        self.options.csharp = False
        web = self.root / 'web-runtime'
        web.mkdir()
        for name in ('index.html', 'index.js', 'index.wasm', 'index.data'):
            (web / name).write_bytes(b'web output')

        def compile_web(root, cache, package, options, config):
            text = (package / 'project_settings/project.canis').read_text()
            self.assertIn('editor: false', text)
            self.assertIn('launchScene: 123', text)
            self.assertTrue((package / 'assets/Prefab.scene').is_file())
            self.assertFalse((package / 'assets/script.cs').exists())
            return web

        with patch.object(release, 'web_environment', return_value={}), \
             patch.object(release, 'configure_native') as native, \
             patch.object(release, 'export_managed') as managed, \
             patch.object(release, 'build_web', side_effect=compile_web):
            release.build(self.options, self.root)
        native.assert_not_called()
        managed.assert_not_called()
        self.assertTrue((self.output / 'index.wasm').is_file())
        self.assertFalse(json.loads((self.output / 'release.json').read_text())['csharp'])
        self.assertEqual(self.settings.read_text(), self.original)


if __name__ == '__main__':
    unittest.main()
