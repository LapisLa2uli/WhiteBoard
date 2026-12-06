"""Generate directory guides from maintained Git files, or check them with --check."""
import argparse
from pathlib import Path, PurePosixPath
import subprocess

ROOT = Path(__file__).resolve().parents[1]
GUIDES = {'INDEX.md', 'DESCRIPTION.md'}
BUNDLES = {'.icon', '.dmgcanvas'}

# New maintained directories must have an explicit purpose.
DIRECTORIES = {
    '.': 'WhiteBoard desktop application, its source, resources, tests, build tools, and documentation.',
    '.cursor': 'Project instructions for the Cursor editor.',
    '.cursor/rules': 'Persistent editor rules for releases and changelog maintenance.',
    '.github': 'GitHub automation configuration for this repository.',
    '.github/workflows': 'Manual Windows, Intel Mac and Apple silicon installer builds and acceptance checks.',
    'src': 'Current Python application source. Start it from the repository root with `python src/run.py`.',
    'src/app': 'Shared presentation helpers, theme settings, filters, status, and Google Calendar integration.',
    'src/blackboard': 'Blackboard authentication, content retrieval, incremental refresh, data models, and storage.',
    'src/host': 'Native desktop windows, browser bridges, document tabs, and platform trust checks.',
    'static': 'HTML, JavaScript, styles, and images rendered by the native desktop web view.',
    'assets': 'Application icons, installer artwork, and the Windows WebView2 loader. Icon Composer and DMG Canvas bundles are opaque design assets; their internal folders are not documented or modified.',
    'assets/webview2': 'Vendored WebView2 loader and its upstream license, notice, and usage information.',
    'packaging': 'Current Windows, Intel Mac and Apple silicon build scripts, installer definitions, and build validation.',
    'tests': 'Python and JavaScript regression checks. Run them from the repository root with `python tools/test.py`.',
    'tools': 'Development utilities for tests, browser checks, loading measurements, and directory documentation.',
    'benchmarks': 'Aggregate performance measurements without account credentials or individual coursework.',
    'docs': 'Project documentation grouped by purpose; READMEs and directory guides remain beside the folders they describe.',
    'docs/architecture': 'Implementation details of current application behavior and data flow.',
    'docs/development': 'Repository layout, development commands, and release maintenance rules.',
    'docs/guides': 'Usage and behavior guides for current application features.',
    'docs/releases': 'Changelog, release implementation records, and historical release reviews.',
    'docs/research': 'Investigations and measured experiments that inform implementation choices.',
    'docs/archive': 'Historical documentation retained for reference, separate from current guidance.',
    'docs/archive/original': 'Documentation for the retired Flet application in `archive/original/`. Its commands and platform claims are historical.',
    'archive': 'Historical application code retained for reference; current builds use `src/`.',
    'archive/original': 'Retired Flet application, including its own source, dependencies, tests, and packaging.',
    'archive/original/.github': 'GitHub automation retained with the retired application.',
    'archive/original/.github/workflows': 'Historical release workflow; not an active root GitHub workflow.',
    'archive/original/app': 'Retired Flet application controllers, navigation, widgets, and presentation helpers.',
    'archive/original/app/views': 'Screen implementations for the retired Flet application.',
    'archive/original/packaging': 'Historical installer scripts and definitions for the retired Flet application.',
    'archive/original/packaging/hooks': 'Historical PyInstaller dependency discovery hooks.',
    'archive/original/packaging/rthooks': 'Historical runtime initialization hooks for packaged applications.',
}

FILES = {
    "review-0.5.0.md": "Published 0.5.0 installers, exact build evidence, signing approval and validation limits.",
    "probe_extension.py": "Runs a disposable synthetic Chromium extension experiment for session requests and frontend reuse.",
    "chrome-extension-feasibility.md": "Evaluates an in-Blackboard extension, code reuse, migration architecture and adoption tradeoffs.",
    "extension-feasibility-2026-12-06.json": "Aggregate results from the disposable Manifest V3 session and frontend reuse experiment.",
    "app-evaluation-followup-2026-12-06.md": "Implementation map, live measurements, regression results and remaining platform limits for the evaluation fixes.",
    "app-evaluation-followup-2026-12-06.json": "Aggregate live request metrics, presentation timings and dependency audit for the evaluation follow-up.",
    "storage_controls.py": "Inspects account storage and clears only scoped course caches and backups.",
    "check_dependencies.py": "Audits pinned and installed build packages against OSV and records an inventory.",
    "download_safety.py": "Applies Windows Internet-zone and macOS quarantine metadata to downloads.",
    '.gitattributes': 'Git attributes controlling text handling and line endings.',
    '.gitignore': 'Excludes local credentials, generated output, environments, and caches from Git.',
    'release-tips.mdc': 'Directs editor agents to the maintained release rules.',
    'installers.yml': 'Builds and checks Windows x64, Intel Mac and Apple silicon installer candidates.',
    'release.yml': 'Historical automated release workflow for the retired app.',
    'accounts.py': 'Selects account-scoped storage and manages retained account data.',
    'browser_credentials.py': 'Removes legacy saved passwords from the retired browser sign-in feature.',
    'crawl.py': 'Coordinates staged course, grade, deadline, and content refresh jobs.',
    'data.py': 'Resolves bundled resources and user data paths and installs storage compatibility helpers.',
    'persistence.py': 'Writes JSON atomically and recovers saved data from backups.',
    'present.py': 'Transforms saved course data into dashboard and content-view responses.',
    'run.py': 'Launches the native window and provides platform smoke-test entry points.',
    'secure_storage.py': 'Protects saved secrets using Windows DPAPI or macOS Keychain.',
    'server.py': 'Handles UI bridge requests for accounts, course data, settings, files, and jobs.',
    'session.py': 'Runs authenticated browser requests with batching, cancellation, and throttling control.',
    'shortcuts.py': 'Creates operating-system launch shortcuts for the application.',
    'version.py': 'Defines the application version and reads packaged build metadata.',
    'filters.py': 'Shared filtering helpers for course and assignment views.',
    'google_calendar.py': 'Google authorization and safe synchronization of managed calendar entries.',
    'palette.py': 'Course color palette definitions and color utilities.',
    'status.py': 'Assignment status labels and presentation helpers.',
    'theme.py': 'Shared theme, appearance, and typography settings.',
    'api.py': 'Retrieves and parses Blackboard courses, deadlines, grades, and course content.',
    'assignment_details.py': 'Extracts assignment instructions and linked or embedded resources.',
    'auth.py': 'Blackboard authentication and session persistence helpers.',
    'file_sizes.py': 'Finds and validates file-size metadata without downloading file bodies.',
    'incremental.py': 'Tracks revisions, reusable content, retries, and confirmed removals.',
    'models.py': 'Structured models for retrieved Blackboard data.',
    'store.py': 'Serializes and restores account snapshots and crawl caches.',
    '_macos.py': 'macOS Cocoa and WKWebView native window implementation.',
    '_windows.py': 'Windows native window and WebView2 implementation.',
    'trust.py': 'Validates browser destinations and native bridge origins.',
    'windows_smoke.py': 'Exercises real WebView2 startup and native bridge behavior.',
    'workers.py': 'Bounded daemon executor for UI bridge actions.',
    'app.js': 'Dashboard interaction, navigation, rendering, and settings behavior.',
    'app.css': 'Dashboard layout, typography, colors, and component styling.',
    'index.html': 'Main dashboard document and its controls.',
    'tabs.html': 'Native document-window tab strip markup.',
    'tabs.js': 'Document tab activation, opening, and closing behavior.',
    'logo.png': 'Application logo image.',
    'logo.ico': 'Windows application icon.',
    'logo.icon': 'Apple Icon Composer source bundle.',
    'dmg.acorn': 'Editable disk-image installer artwork.',
    'dmg.dmgcanvas': 'DMG Canvas design bundle for installer layout and artwork.',
    'WebView2Loader.dll': 'Microsoft loader library used to initialize WebView2.',
    'LICENSE.txt': 'Upstream dependency license terms.',
    'NOTICE.txt': 'Upstream dependency attribution notices.',
    'build_windows.ps1': 'Builds the Windows app, runs native checks, and optionally produces an installer.',
    'build_macos.sh': 'Builds the macOS app and disk image with native validation.',
    'check_environment.py': 'Checks interpreter and pinned build dependency versions.',
    'prepare.py': 'Validates release inputs and writes source revision metadata.',
    'requirements-build.txt': 'Pinned dependencies needed to build installers.',
    'entitlements.plist': 'macOS signing entitlements.',
    'whiteboard.spec': 'PyInstaller application bundle definition.',
    'whiteboard-macos.spec': 'Native Intel and Apple silicon PyInstaller application bundle definition.',
    'whiteboard.iss': 'Inno Setup Windows installation and uninstallation definition.',
    'benchmark_concurrency.py': 'Bounded live-school trials of parallel loading limits.',
    'benchmark_loading.py': 'Synthetic comparison of loading and presentation strategies.',
    'test.py': 'Runs isolated Python regressions, JavaScript checks, and directory-guide validation.',
    'verify_navigation.py': 'Synthetic Playwright interaction checks against the actual dashboard UI.',
    'update_directory_docs.py': 'Regenerates or checks directory guides using the maintained Git file inventory.',
    'concurrency-2026-12-05.json': 'Aggregate results from the December 2026 native concurrency trials.',
    'app-evaluation-2026-12-05.json': 'Aggregate live timings, synthetic probes, and dependency checks from the application evaluation.',
    'app-evaluation-2026-12-05.md': 'Detailed security, performance, reliability, and user-experience evaluation with prioritized recommendations.',
    'evaluation-contents.png': 'Synthetic Contents screenshot used for the keyboard-accessibility evaluation.',
    'evaluation-narrow-settings.png': 'Synthetic Settings screenshot showing navigation at an 800 by 600 viewport.',
    'browser-signin.md': 'External browser sign-in behavior and fallback rules.',
    'CHANGELOG.md': 'User-facing changes grouped by release.',
    'implementation-0.4.0.md': 'Release 0.4.0 implementation results and acceptance limitations.',
    'review-0.4.0.md': 'Historical baseline review and evidence references for release 0.4.0.',
    'concurrency-benchmark.md': 'Measured parallel loading trials and reproduction commands.',
    'release-tips.md': 'Commit, changelog, signing, installer, and publication rules.',
    'repository-layout.md': 'Source layout, resource resolution, development commands, and guide maintenance.',
    'Features.md': 'Historical feature overview for the retired application.',
    'Home.md': 'Historical documentation landing page for the retired application.',
    'Installation.md': 'Historical installation and source-run instructions.',
    'User-Guide.md': 'Historical screen and control reference.',
    'requirements.txt': 'Dependencies for the retired Flet application.',
    'blackboard_client.py': 'Historical Blackboard client and data retrieval implementation.',
    'run_whiteboard.py': 'Launcher for the retired application.',
    'bundle_runtime.py': 'Historical browser and runtime bundling helper.',
    'generate_icons.py': 'Historical icon generation helper.',
    'generate_version_info.py': 'Historical Windows executable version metadata generator.',
    'installed-by-setup.txt': 'Marker identifying installation by the historical Windows setup program.',
    'release_notes.py': 'Historical GitHub release-notes generator.',
    'hook-flet.py': 'Discovers Flet resources for historical packaging.',
    'hook-flet_desktop.py': 'Discovers the Flet desktop runtime for historical packaging.',
    'hook-playwright.sync_api.py': 'Discovers Playwright resources for historical packaging.',
    'pyi_rth_whiteboard.py': 'Initializes runtime paths in the historical packaged app.',
}


def inventory():
    output = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode('utf-8')
    files = set()
    for name in output.split('\0'):
        if not name or not (ROOT / name).is_file():
            continue
        parts = PurePosixPath(name).parts
        for i, part in enumerate(parts):
            if PurePosixPath(part).suffix in BUNDLES:
                name = '/'.join(parts[:i + 1])
                break
        files.add(PurePosixPath(name))
    return files


def describe(path):
    name = path.name
    if name == 'INDEX.md':
        return 'Inventory of this directory and the purpose of each maintained entry.'
    if name == 'DESCRIPTION.md':
        return 'Purpose and documentation scope of this directory.'
    if name == 'README.md':
        return 'Introduction and usage instructions for this part of the project.'
    if name == '__init__.py':
        return 'Package initialization and public imports.'
    if path.parts[0] == 'tests' or name.startswith('test_'):
        return 'Regression checks for ' + path.stem.removeprefix('test_').replace('_', ' ') + '.'
    if name == 'incremental-refresh.md':
        return ('Investigation of Blackboard change detection capabilities.' if 'research' in path.parts
                else 'Incremental refresh behavior, cache rules, and validation results.')
    if name in FILES:
        return FILES[name]
    if str(path).startswith('archive/original/app/'):
        return 'Historical ' + path.stem.strip('_').replace('_', ' ') + ' application component.'
    raise ValueError(f'Add a purpose for {path} to FILES in {__file__}')


def generated_guides():
    files = inventory()
    directories = {PurePosixPath('.')}
    for path in files:
        directories.update(path.parents)
    unknown = {str(p) for p in directories} - DIRECTORIES.keys()
    if unknown:
        raise ValueError(f'Add directory purposes to DIRECTORIES: {sorted(unknown)}')
    for directory in directories:
        files.update(directory / name for name in GUIDES)
    results = {}
    for directory in sorted(directories):
        purpose = DIRECTORIES[str(directory)]
        title = 'WhiteBoard' if str(directory) == '.' else str(directory)
        scope = ('These guides describe maintained Git files. Generated builds, environments, caches, '
                 'private credentials, and opaque design-bundle internals are excluded. '
                 'See [repository layout](' + ('../' * len(directory.parts)) +
                 'docs/development/repository-layout.md) for maintenance instructions.')
        results[directory / 'DESCRIPTION.md'] = f'# {title} description\n\n{purpose}\n\n{scope}\n'
        lines = [f'# {title} index', '', purpose, '', '| Entry | Purpose |', '| --- | --- |']
        children = [(p, True) for p in directories if p != directory and p.parent == directory]
        children += [(p, False) for p in files if p.parent == directory]
        for path, is_dir in sorted(children, key=lambda entry: (not entry[1], entry[0].name.casefold())):
            label = path.name + ('/' if is_dir else '')
            link = path.name + ('/INDEX.md' if is_dir else '')
            description = DIRECTORIES[str(path)] if is_dir else describe(path)
            lines.append(f'| [{label}]({link}) | {description} |')
        results[directory / 'INDEX.md'] = '\n'.join(lines) + '\n'
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if guides are missing or out of date')
    args = parser.parse_args()
    stale = []
    guides = generated_guides()
    for path, content in guides.items():
        destination = ROOT / path
        if args.check:
            if not destination.is_file() or destination.read_text(encoding='utf-8') != content:
                stale.append(str(path))
        else:
            destination.write_text(content, encoding='utf-8')
    if stale:
        raise SystemExit('Run python tools/update_directory_docs.py to update: ' + ', '.join(stale))
    print(f'{"Checked" if args.check else "Updated"} {len(guides)} directory guides.')


if __name__ == '__main__':
    main()
