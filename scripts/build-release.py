#!/usr/bin/env python3
"""Build and package a saved Canis project. Used by the editor Release dialog."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ('desktop', 'web', 'desktop-vr', 'vr')
VR_UNAVAILABLE = ('Standalone Quest/Android VR is not implemented in Canis. It needs an Android '
                  'application/lifecycle, an OpenXR GLES or Vulkan backend, and ARM64 C# hosting. '
                  'Use Desktop VR for a PC-connected headset.')


def run(command, **kwargs):
    print('\n> ' + shlex.join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), check=True, **kwargs)


def setting(text, key, default=''):
    match = re.search(r'^' + re.escape(key) + r':\s*([^\r\n]*)', text, re.M)
    return match.group(1).strip().strip('\"\'') if match else default


def set_setting(text, key, value):
    line = key + ': ' + str(value)
    pattern = r'^' + re.escape(key) + r':[^\r\n]*'
    return re.sub(pattern, lambda _: line, text, flags=re.M) if re.search(pattern, text, re.M) else text + '\n' + line + '\n'


def validate(root, output, scene, platform, csharp, project=None):
    project = (project or root / 'project').resolve()
    if platform == 'vr':
        raise ValueError(VR_UNAVAILABLE)
    if platform not in PLATFORMS:
        raise ValueError('Unknown release platform.')
    if sys.platform not in ('linux', 'win32'):
        raise ValueError('The release packager currently supports Linux and Windows hosts.')
    if not str(output).strip() or output == root or root.is_relative_to(output):
        raise ValueError('Choose a separate output folder, outside the project sources.')
    if output.is_relative_to(project) or project.is_relative_to(output):
        raise ValueError('The output folder cannot contain or be inside the open project.')
    # A new child under Builds/ is fine; exporting into assets/build caches is not.
    for name in ('project', 'project_settings', 'canis', 'game', 'external', 'scripts', 'cmake', 'docs', '.git', 'build'):
        if output.is_relative_to(root / name):
            raise ValueError('The output folder cannot be inside source assets, engine files, or build caches.')
    if output.is_relative_to(root) and output.relative_to(root).parts[0].startswith('build-'):
        raise ValueError('Choose an output folder outside CMake build caches.')
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Choose a new or empty output folder. Existing files will not be overwritten.')
    asset = (project / scene).resolve()
    if not scene.startswith('assets/') or not asset.is_relative_to(project / 'assets') or asset.suffix != '.scene' or not asset.is_file():
        raise ValueError('Startup scene must be an existing assets/...scene file inside this project.')
    if not csharp and 'Canis::ManagedScripts:' in asset.read_text():
        raise ValueError('The startup scene uses C# components. Enable C# scripting.')
    config = project / 'project_settings/project.canis'
    if not config.is_file() and project == root / 'project':
        config = root / 'project_settings/project.canis'
    text = config.read_text()
    executable = setting(text, 'executableName', 'c-engine')
    if not re.fullmatch(r'[A-Za-z0-9_.+-]+', executable) or executable in ('.', '..'):
        raise ValueError('Invalid executableName in project settings.')
    meta = Path(str(asset) + '.meta')
    uuid = setting(meta.read_text(), 'UUID') if meta.is_file() else ''
    if not uuid.isdigit():
        raise ValueError('Startup scene needs an imported .meta UUID. Open/import it in the editor first.')
    return text, executable, uuid


@contextlib.contextmanager
def build_lock(cache):
    """OS-owned lock: survives neither a crash nor an interrupted editor build."""
    cache.mkdir(parents=True, exist_ok=True)
    with (cache / 'release.lock').open('a+b') as lock:
        try:
            if os.name == 'nt':
                import msvcrt
                lock.write(b'0'); lock.flush(); lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError('Another release build is running for this project.') from None
        yield


def copy_assets(project, package):
    shutil.copytree(project / 'assets', package / 'assets')


def strip_sources(package):
    for path in list((package / 'assets').rglob('*')):
        if path.is_file() and (path.suffix == '.cs' or path.name.endswith('.cs.meta')):
            path.unlink()
    # Editor-only scripts/assets do not belong in a runtime package.
    for path in sorted((package / 'assets').rglob('Editor'), reverse=True):
        if path.is_dir():
            shutil.rmtree(path)


def configure_native(root, cache, config, options):
    build = cache / ('native-vr' if options.platform == 'desktop-vr' else 'native')
    runtime = build / 'runtime'
    command = ['cmake', '-S', root, '-B', build,
               '-DCMAKE_BUILD_TYPE=' + ('RelWithDebInfo' if options.development else 'Release'),
               '-DBUILD_TESTING=OFF', '-DCANIS_ENABLE_EDITOR=OFF',
               '-DCANIS_ENABLE_CSHARP=' + ('ON' if options.csharp else 'OFF'),
               '-DCANIS_ENABLE_OPENXR=' + ('ON' if options.platform == 'desktop-vr' else 'OFF'),
               '-DCANIS_ENABLE_STEAM_AUDIO=' + ('ON' if options.steam_audio and options.platform != 'web' else 'OFF'),
               '-DCANIS_PROJECT_CONFIG=' + str(config),
               '-DCANIS_DESKTOP_RUNTIME_OUTPUT_DIRECTORY=' + str(runtime)]
    # Reuse an already downloaded SDK, without sharing compiler output with the editor.
    steam = root / 'build/_deps/canis_steam_audio-src/steamaudio'
    if not steam.is_dir():
        steam = steam.parent
    if (steam / 'include/phonon.h').is_file():
        command += ['-DCANIS_STEAM_AUDIO_ROOT=' + str(steam)]
    run(command)
    run(['cmake', '--build', build, '--config', 'RelWithDebInfo' if options.development else 'Release', '--parallel', options.jobs])
    # Multi-config generators put executable and its DLLs in a configuration subdirectory.
    variant = runtime / ('RelWithDebInfo' if options.development else 'Release')
    return variant if variant.is_dir() else runtime


def export_managed(package, executable, scene, project):
    env = os.environ.copy()
    for key in ('CANIS_START_SCENE', 'CANIS_MANAGED_PLAYER', 'CANIS_EDITOR_AUTOPLAY'):
        env.pop(key, None)
    env.update(CANIS_EDITOR='0', CANIS_EDITOR_RUNTIME='0', SDL_AUDIODRIVER='dummy',
               CANIS_EXPORT_MANAGED=str(package / 'managed'), CANIS_MANAGED_SOURCE_ROOT=str(project / 'assets'))
    command = [package / executable, '--offscreen', '--force-game-only', '--fixed-delta', '.016666667',
               '--launch-scene', scene, '--stop-at', '.05', '--no-final-capture']
    if sys.platform == 'linux' and shutil.which('xvfb-run'):
        command = ['xvfb-run', '-a'] + command
    run(command, cwd=package, env=env, timeout=180)
    if not (package / 'managed/player.json').is_file():
        raise ValueError('Managed export did not produce managed/player.json. See compiler output above.')
    shutil.rmtree(package / 'Library', ignore_errors=True)
    shutil.rmtree(package / 'artifacts', ignore_errors=True)


def web_environment():
    env = os.environ.copy()
    sdk = Path(env.get('CANIS_EMSDK_ROOT', env.get('EMSDK', str(Path.home() / '.cache/c-engine/emsdk'))))
    if (sdk / 'upstream/emscripten/emcc.py').exists():
        env['EMSDK'] = str(sdk)
        env['PATH'] = str(sdk / 'upstream/emscripten') + os.pathsep + env.get('PATH', '')
    elif not env.get('EMSCRIPTEN') and not Path('/usr/share/emscripten').exists():
        raise ValueError('Web requires Emscripten. Run scripts/ensure_emsdk.sh or set CANIS_EMSDK_ROOT.')
    return env


def build_web(root, cache, package, options, config):
    env = web_environment()
    build = cache / 'web'
    # Keep web inputs stable between builds while always refreshing asset contents.
    inputs = cache / 'web-input'
    shutil.rmtree(inputs, ignore_errors=True)
    shutil.copytree(package / 'assets', inputs / 'assets')
    shutil.copytree(package / 'project_settings', inputs / 'project_settings')
    command = ['cmake', '-S', root, '-B', build,
               '-DCMAKE_TOOLCHAIN_FILE=' + str(root / 'cmake/toolchains/emscripten.cmake'),
               '-DCMAKE_BUILD_TYPE=' + ('RelWithDebInfo' if options.development else 'Release'),
               '-DBUILD_TESTING=OFF', '-DCANIS_ENABLE_EDITOR=OFF', '-DCANIS_ENABLE_OPENXR=OFF',
               '-DCANIS_ENABLE_STEAM_AUDIO=OFF', '-DCANIS_ENABLE_CSHARP=' + ('ON' if options.csharp else 'OFF'),
               '-DCANIS_PROJECT_CONFIG=' + str(config), '-DCANIS_BUILD_ASSETS_DIRECTORY=' + str(inputs / 'assets'),
               '-DCANIS_BUILD_SETTINGS_DIRECTORY=' + str(inputs / 'project_settings')]
    if options.csharp:
        shutil.copytree(package / 'managed', inputs / 'managed')
        dotnet = os.environ.get('CANIS_DOTNET_EXECUTABLE')
        local = Path.home() / '.cache/c-engine/dotnet-web/dotnet'
        if not dotnet:
            dotnet = str(local) if local.is_file() else shutil.which('dotnet')
        if not dotnet:
            raise ValueError('Web C# builds require .NET 10 with the wasm-tools workload.')
        command += ['-DCANIS_WEB_MANAGED_INPUT=' + str(inputs / 'managed'),
                    '-DCANIS_WEB_START_SCENE=' + options.scene, '-DCANIS_DOTNET_EXECUTABLE=' + dotnet]
    run(command, env=env)
    # Force regeneration when switching scripting mode; never publish a stale managed bundle.
    shutil.rmtree(build / 'web', ignore_errors=True)
    (build / 'web').mkdir(parents=True)
    (build / 'managed/web.stamp').unlink(missing_ok=True)
    run(['cmake', '--build', build, '--parallel', options.jobs], env=env)
    if not (build / 'web/index.html').is_file():
        raise ValueError('Web build did not produce index.html.')
    return build / 'web'


def launchers(package, executable, options):
    args = ['--launch-scene', options.scene] + (['--vr'] if options.platform == 'desktop-vr' else [])
    if os.name == 'nt':
        # Batch metacharacters cannot appear in the executable name; reject unsafe scene paths.
        if any(c in options.scene for c in '%!\r\n\"&|<>^'):
            raise ValueError('The scene path contains characters unsupported by Windows launchers.')
        (package / 'play.cmd').write_text('@echo off\ncd /d "%~dp0"\n"' + executable + '" ' + subprocess.list2cmdline(args) + ' %*\n')
    else:
        (package / 'play.sh').write_text('#!/usr/bin/env sh\nset -eu\ncd -- "$(dirname -- "$0")"\nexec ' + shlex.join(['./' + executable] + args) + ' "$@"\n')
        (package / 'play.sh').chmod(0o755)


def publish(source, output):
    # A sibling staging folder allows the final rename to be atomic on the destination disk.
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.canis-release-', dir=output.parent) as temp:
        ready = Path(temp) / 'ready'
        shutil.copytree(source, ready)
        if output.exists():
            output.rmdir()  # Refuses files added since validation; never recursively deletes user data.
        ready.rename(output)


def build(options, root=ROOT):
    root = root.resolve()
    output = options.output.expanduser().resolve()
    project = (getattr(options, 'project', None) or root / 'project').expanduser().resolve()
    config_text, name, uuid = validate(root, output, options.scene, options.platform, options.csharp, project)
    if options.platform == 'web':
        web_environment()  # Fail early before a potentially expensive native compiler build.
    cache = root / 'build/editor-release'
    with build_lock(cache):
        config = cache / 'settings/project.canis'
        config.parent.mkdir(parents=True, exist_ok=True)
        text = set_setting(set_setting(config_text, 'launchScene', uuid), 'editor', 'false')
        config.write_text(text)
        with tempfile.TemporaryDirectory(prefix='package-', dir=cache) as temporary:
            package = Path(temporary)
            copy_assets(project, package)
            settings = project / 'project_settings'
            if not settings.is_dir() and project == root / 'project':
                settings = root / 'project_settings'
            shutil.copytree(settings, package / 'project_settings', ignore=shutil.ignore_patterns('editor.conf'))
            shutil.copy2(config, package / 'project_settings/project.canis')
            if options.platform != 'web' or options.csharp:
                runtime = configure_native(root, cache, config, options)
                executable = name + ('.exe' if os.name == 'nt' else '')
                if not (runtime / executable).is_file():
                    raise ValueError('Native build did not produce ' + executable)
                # This isolated directory contains only build products and redistributable SDK libraries.
                for path in runtime.iterdir():
                    if path.is_file() and (path.name == executable or '.so' in path.name or path.suffix.lower() in ('.dll', '.dylib', '.pdb')):
                        if path.suffix != '.pdb' or options.development:
                            shutil.copy2(path, package / path.name)
                if (runtime / 'licenses').exists():
                    shutil.copytree(runtime / 'licenses', package / 'licenses')
                if options.csharp:
                    export_managed(package, executable, options.scene, project)
                launchers(package, executable, options)
            strip_sources(package)
            if not options.development:
                for symbols in package.rglob('*.pdb'):
                    symbols.unlink()
            if options.platform == 'web':
                package = build_web(root, cache, package, options, config)
            for source, target in ((root / 'LICENSE', 'LICENSE'), (root / 'canis/LICENSE', 'CANIS-LICENSE')):
                if source.is_file():
                    shutil.copy2(source, package / target)
            (package / 'release.json').write_text(json.dumps(dict(platform=options.platform, scene=options.scene,
                development=options.development, csharp=options.csharp,
                steam_audio=options.steam_audio and options.platform != 'web', host=sys.platform), indent=2) + '\n')
            info = ('Serve this folder over HTTP(S), then open index.html. For a local test: python3 -m http.server 8000\n'
                    if options.platform == 'web' else
                    'Launch using play.sh (Linux) or play.cmd (Windows). Built for this host OS/architecture.\n'
                    'Requires host graphics/audio drivers and standard platform libraries.\n' +
                    ('Requires a matching 64-bit .NET 10 runtime (no SDK needed).\n' if options.csharp else '') +
                    ('Requires the OpenXR loader and an active PC headset runtime.\n' if options.platform == 'desktop-vr' else ''))
            (package / 'README.txt').write_text('Canis release\n\n' + info + '\nSee release.json for build options. All saved runtime assets are included.\n')
            publish(package, output)
    print('\nBuild complete: ' + str(output), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', choices=PLATFORMS, default='desktop')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scene', required=True)
    parser.add_argument('--project', type=Path, help='Open project folder containing assets/ and project_settings/')
    parser.add_argument('--development', action='store_true')
    parser.add_argument('--csharp', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--steam-audio', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--jobs', type=int, default=min(8, os.cpu_count() or 1))
    options = parser.parse_args()
    if options.jobs < 1:
        parser.error('--jobs must be positive')
    try:
        build(options)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print('\nBuild failed: ' + str(error), file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
