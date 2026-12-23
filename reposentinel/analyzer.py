"""Bounded, read-only source and Git analysis. Never import audited modules."""
from __future__ import annotations

import ast
import collections
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tomllib
from dataclasses import dataclass, field
from typing import Any

MAX_FILES = 1500
MAX_BYTES = 1_000_000
MAX_TOTAL_BYTES = 20_000_000
SKIP = {'.git', '.venv', 'venv', 'env', 'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', 'build', 'dist', '.tox', 'site-packages', '.idea', '.vscode', '.cache'}


class AuditError(ValueError):
    """An actionable error safe to return to the MCP client."""


def bounded_int(value: int, name: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise AuditError(f'{name} must be an integer between {low} and {high}.')
    return value


def is_test(path: str) -> bool:
    p = PurePosixPath(path)
    return 'tests' in p.parts or 'test' in p.parts or p.name.startswith('test_') or p.name.endswith('_test.py') or p.name == 'conftest.py'


def module_name(path: str) -> str:
    parts = list(PurePosixPath(path).with_suffix('').parts)
    if parts and parts[0] == 'src':
        parts = parts[1:]
    if parts and parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts)


@dataclass
class Source:
    path: str
    module: str
    lines: int
    tree: ast.Module | None
    parse_error: str | None = None


@dataclass
class Snapshot:
    sources: dict[str, Source] = field(default_factory=dict)
    all_files: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    scan_limited: bool = False


class Repository:
    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        if not self.root.is_dir():
            raise AuditError('Configured repository must be an existing directory.')

    def snapshot(self) -> Snapshot:
        snap = Snapshot()
        total_bytes = 0
        for base, dirs, files in os.walk(self.root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith('.') and not (Path(base) / d).is_symlink())
            for name in sorted(files):
                if len(snap.all_files) >= MAX_FILES:
                    snap.scan_limited = True
                    return snap
                p = Path(base) / name
                rel = p.relative_to(self.root).as_posix()
                if p.is_symlink() or not p.is_file() or name.startswith('.'):
                    continue
                snap.all_files.append(rel)
                if p.suffix != '.py':
                    continue
                try:
                    size = p.stat().st_size
                    if size > MAX_BYTES or total_bytes + size > MAX_TOTAL_BYTES:
                        snap.skipped.append(rel)
                        snap.scan_limited = True
                        continue
                    raw = p.read_bytes()
                    total_bytes += len(raw)
                    try:
                        tree = ast.parse(raw, filename=rel)
                        error = None
                    except (SyntaxError, ValueError, RecursionError) as exc:
                        tree = None
                        error = f'{type(exc).__name__} at line {getattr(exc, "lineno", None)}'
                    snap.sources[rel] = Source(rel, module_name(rel), len(raw.splitlines()), tree, error)
                except OSError:
                    snap.skipped.append(rel)
                    snap.scan_limited = True
        return snap

    @staticmethod
    def _module_index(snap: Snapshot) -> dict[str, str]:
        index: dict[str, str] = {}
        ambiguous: set[str] = set()
        for path, src in sorted(snap.sources.items()):
            if not src.module or src.module in ambiguous:
                continue
            if src.module in index:
                index.pop(src.module)
                ambiguous.add(src.module)
            else:
                index[src.module] = path
        return index

    @staticmethod
    def _resolve_import(index: dict[str, str], name: str) -> str | None:
        # A dotted name may refer to an attribute exported by its longest local module.
        while name:
            if name in index:
                return index[name]
            name = name.rpartition('.')[0]
        return None

    def graph(self, snap: Snapshot) -> tuple[dict[str, set[str]], list[dict[str, Any]], list[str]]:
        index = self._module_index(snap)
        edges: dict[str, set[str]] = {p: set() for p in snap.sources}
        evidence = []
        external = set()
        for path, src in sorted(snap.sources.items()):
            if src.tree is None:
                continue
            for n in ast.walk(src.tree):
                candidates: list[tuple[str, str | None]] = []
                if isinstance(n, ast.Import):
                    for alias in n.names:
                        candidates.append((alias.name, None))
                elif isinstance(n, ast.ImportFrom):
                    base = n.module or ''
                    if n.level:
                        package = src.module.split('.') if path.endswith('/__init__.py') else src.module.split('.')[:-1]
                        if n.level > len(package):
                            continue
                        keep = len(package) - n.level + 1
                        base = '.'.join(package[:keep] + ([base] if base else []))
                    for alias in n.names:
                        candidate = '.'.join(x for x in (base, alias.name) if x and x != '*')
                        candidates.append((candidate, base))
                for candidate, fallback in candidates:
                    target = self._resolve_import(index, candidate) or (self._resolve_import(index, fallback) if fallback else None)
                    if target and target != path:
                        edges[path].add(target)
                        evidence.append({'importer': path, 'dependency': target, 'line': n.lineno, 'import': candidate})
                    elif not target and candidate and not (isinstance(n, ast.ImportFrom) and n.level):
                        external.add(candidate.split('.')[0])
        evidence.sort(key=lambda x: (x['importer'], x['dependency'], x['line']))
        return edges, evidence, sorted(external)

    @staticmethod
    def _find_path(snap: Snapshot, path: str) -> str:
        if not isinstance(path, str) or len(path) > 500:
            raise AuditError('path must be a repository-relative Python file path.')
        rel = path.replace('\\', '/')
        if rel.startswith('/') or '..' in PurePosixPath(rel).parts or re.match(r'^[A-Za-z]:', rel):
            raise AuditError('Paths must stay within the configured repository; use a relative path.')
        rel = str(PurePosixPath(rel))
        if rel not in snap.sources:
            raise AuditError('Python file not found in the bounded scan; use analyze_repository to find available files.')
        return rel

    @staticmethod
    def _quality(snap: Snapshot) -> list[dict[str, Any]]:
        output = []
        for path, src in sorted(snap.sources.items()):
            if src.tree is None:
                output.append({'file': path, 'line': None, 'rule': 'PARSE_ERROR', 'severity': 'warning', 'detail': src.parse_error})
                continue
            for n in ast.walk(src.tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    # Nested functions/classes are separate scopes, not part of this metric.
                    children = list(n.body)
                    complexity = 1
                    while children:
                        node = children.pop()
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                            continue
                        if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler, ast.Assert)):
                            complexity += 1
                        elif isinstance(node, ast.BoolOp):
                            complexity += len(node.values) - 1
                        elif isinstance(node, ast.comprehension):
                            complexity += 1 + len(node.ifs)
                        elif isinstance(node, ast.Match):
                            complexity += max(0, len(node.cases) - 1)
                        children.extend(ast.iter_child_nodes(node))
                    if complexity >= 7:
                        output.append({'file': path, 'line': n.lineno, 'rule': 'COMPLEX_FUNCTION', 'severity': 'warning', 'detail': f'{n.name}: approximate branching complexity {complexity}', 'metric': complexity})
                    length = (n.end_lineno or n.lineno) - n.lineno + 1
                    if length > 60:
                        output.append({'file': path, 'line': n.lineno, 'rule': 'LONG_FUNCTION', 'severity': 'info', 'detail': f'{n.name}: {length} lines', 'metric': length})
                    defaults = [*n.args.defaults, *[x for x in n.args.kw_defaults if x is not None]]
                    if any(isinstance(x, (ast.List, ast.Dict, ast.Set)) for x in defaults):
                        output.append({'file': path, 'line': n.lineno, 'rule': 'MUTABLE_DEFAULT', 'severity': 'warning', 'detail': f'{n.name}: mutable default argument'})
                elif isinstance(n, ast.ExceptHandler) and n.type is None:
                    output.append({'file': path, 'line': n.lineno, 'rule': 'BARE_EXCEPT', 'severity': 'warning', 'detail': 'Bare exception handler may hide errors.'})
                elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {'eval', 'exec'}:
                    output.append({'file': path, 'line': n.lineno, 'rule': 'DYNAMIC_EXECUTION', 'severity': 'warning', 'detail': f'{n.func.id} call; review input trust boundary.'})
        return sorted(output, key=lambda x: (x['file'], x['line'] or 0, x['rule']))

    def _git(self, args: list[str]) -> str:
        # No shell, no hooks, no external diff, no network, no command from tool input.
        env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_PAGER': 'cat', 'GIT_NO_REPLACE_OBJECTS': '1'}
        for key in list(env):
            if key in {'GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_COMMON_DIR','GIT_NAMESPACE','GIT_OBJECT_DIRECTORY','GIT_ALTERNATE_OBJECT_DIRECTORIES'} or key.startswith('GIT_CONFIG_KEY_') or key.startswith('GIT_CONFIG_VALUE_') or key in {'GIT_CONFIG_COUNT','GIT_CONFIG_PARAMETERS'}:
                env.pop(key, None)
        try:
            proc = subprocess.run(['git', '-c', 'core.hooksPath=' + os.devnull, '-c', 'core.fsmonitor=false', '-C', str(self.root), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15, env=env)
        except FileNotFoundError as exc:
            raise AuditError('Git executable not found; install Git to analyze history.') from exc
        except subprocess.TimeoutExpired as exc:
            raise AuditError('Git analysis timed out; use a smaller commit limit.') from exc
        if proc.returncode:
            raise AuditError('Git history unavailable. Configure a repository root containing committed Git history.')
        return proc.stdout

    def summary(self, limit: int = 100) -> dict:
        bounded_int(limit, 'limit', 1, 250)
        s = self.snapshot()
        extensions = collections.Counter(PurePosixPath(p).suffix or '(none)' for p in s.all_files)
        return {'repository': self.root.name, 'files_scanned': len(s.all_files), 'python_files': len(s.sources), 'python_lines': sum(v.lines for v in s.sources.values()), 'test_files': sum(is_test(p) for p in s.sources), 'extensions': dict(sorted(extensions.items())), 'python_paths': sorted(s.sources)[:limit], 'paths_truncated': len(s.sources) > limit, 'parse_errors': [p for p,v in s.sources.items() if v.parse_error], 'skipped_python_files': s.skipped[:100], 'scan_limited': s.scan_limited, 'scope': 'Current working-tree files; hidden paths, symlinks and build/vendor directories excluded.'}

    def dependencies(self, limit: int = 100) -> dict:
        bounded_int(limit, 'limit', 1, 250)
        s = self.snapshot()
        graph, evidence, external = self.graph(s)
        reverse = collections.Counter(x for targets in graph.values() for x in targets)
        declared = self._declared(s)
        return {'python_files': len(graph), 'internal_edges': sum(map(len, graph.values())), 'evidence': evidence[:limit], 'evidence_truncated': len(evidence) > limit, 'external_or_unresolved_import_roots': external[:limit], 'declared_dependencies': declared[:limit], 'most_imported_files': [{'file': p, 'importers': n} for p,n in sorted(reverse.items(), key=lambda t:(-t[1], t[0]))[:limit]], 'scan_limited': s.scan_limited, 'limitation': 'Static imports only; unresolved imports include stdlib, packages and ambiguous local names. Dynamic imports are not modeled.'}

    def _declared(self, s: Snapshot) -> list[str]:
        declared = set()
        for rel in ('requirements.txt','pyproject.toml'):
            if rel not in s.all_files:
                continue
            p = self.root / rel
            try:
                if p.stat().st_size > MAX_BYTES:
                    continue
                data = p.read_text(encoding='utf-8')
                if rel == 'pyproject.toml':
                    values = tomllib.loads(data).get('project',{}).get('dependencies',[])
                else:
                    values = data.splitlines()
                for value in values:
                    # Return package names only; never echo URL credentials or inline config.
                    match = re.match(r'^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)(?=\s*(?:\[|[<>=!~;@#]|$))', value)
                    if match:
                        declared.add(match.group(1).lower())
            except (OSError, UnicodeError, ValueError, TypeError):
                continue
        return sorted(declared)

    def issues(self, limit: int = 100) -> dict:
        bounded_int(limit, 'limit', 1, 250)
        s = self.snapshot()
        findings = self._quality(s)
        return {'total_findings': len(findings), 'findings': findings[:limit], 'truncated': len(findings)>limit, 'rule_counts': dict(collections.Counter(x['rule'] for x in findings)), 'scan_limited': s.scan_limited, 'limitation': 'Heuristics, not a complete security scan. Review each finding in context.'}

    def history(self, commits: int = 100, limit: int = 30) -> dict:
        bounded_int(commits,'commits',1,500)
        bounded_int(limit,'limit',1,100)
        top = self._git(['rev-parse','--show-toplevel']).strip()
        if Path(top).resolve() != self.root:
            raise AuditError('Configure the exact Git top-level directory, not a subfolder.')
        ids = self._git(['rev-list',f'--max-count={commits}','HEAD']).splitlines()
        counts = collections.Counter()
        # No commit messages or author emails are disclosed; names are NUL-delimited.
        output = self._git(['log',f'--max-count={commits}','--format=%x1e','--name-only','--no-renames','--no-ext-diff','-z','HEAD','--'])
        for commit in output.split('\x1e'):
            if not commit.strip('\x00\n'):
                continue
            # Git inserts a formatting newline before the first filename.
            names = {x[1:] if i == 0 and x.startswith('\n') else x for i,x in enumerate(commit.lstrip('\x00').split('\x00')) if x.strip('\n')}
            counts.update(p for p in names if p and not p.startswith('.') and not any(x in SKIP for x in PurePosixPath(p).parts))
        return {'commits_examined':len(ids), 'hotspots':[{'file':p,'commits_touched':n} for p,n in sorted(counts.items(),key=lambda t:(-t[1],t[0]))[:limit]], 'scope':'Recent commits reachable from HEAD; rename tracking disabled, merge changes may be undercounted.'}

    def impact(self, path: str, depth: int = 5, limit: int = 100) -> dict:
        bounded_int(depth,'depth',1,20)
        bounded_int(limit,'limit',1,250)
        s = self.snapshot()
        p = self._find_path(s,path)
        g, evidence, _ = self.graph(s)
        reverse: dict[str, set[str]] = collections.defaultdict(set)
        for importer,targets in g.items():
            for target in targets:
                reverse[target].add(importer)
        distances={p:0}
        parents={}
        queue=collections.deque([p])
        while queue:
            cur=queue.popleft()
            if distances[cur] >= depth:
                continue
            for x in sorted(reverse[cur]):
                if x not in distances:
                    distances[x]=distances[cur]+1
                    parents[x]=cur
                    queue.append(x)
        records=[]
        for x,d in sorted(distances.items(), key=lambda t:(t[1],t[0])):
            if x==p: continue
            chain=[x]
            while chain[-1] != p:
                chain.append(parents[chain[-1]])
            records.append({'file':x,'distance':d,'dependency_chain':chain,'is_test':is_test(x)})
        used_edges={(a,b) for item in records[:limit] for a,b in zip(item['dependency_chain'],item['dependency_chain'][1:])}
        return {'changed_file':p,'potential_dependents':len(records),'direct_dependents':len(reverse[p]),'affected':records[:limit],'suggested_tests':[r['file'] for r in records if r['is_test']][:limit],'evidence':[e for e in evidence if (e['importer'],e['dependency']) in used_edges][:limit*2],'truncated':len(records)>limit,'depth_limit':depth,'scan_limited':s.scan_limited,'limitation':'Reverse static-import reachability suggests potential file-level impact, not proven runtime or symbol-level impact.'}

    def test_gaps(self, limit: int = 100) -> dict:
        bounded_int(limit,'limit',1,250)
        s=self.snapshot()
        g,_,_=self.graph(s)
        tests=sorted(p for p in g if is_test(p))
        modules=sorted(p for p in g if not is_test(p) and not p.endswith('/__init__.py') and p!='__init__.py')
        result=[]
        for p in modules:
            name=PurePosixPath(p).stem
            direct=sorted(t for t in tests if p in g[t])
            name_match=sorted(t for t in tests if PurePosixPath(t).stem in {f'test_{name}',f'{name}_test'})
            matches=sorted(set(direct+name_match))
            result.append({'file':p,'matching_tests':matches,'direct_import_tests':direct,'filename_matches':name_match,'status':'mapped' if matches else 'not_mapped'})
        gaps=[r['file'] for r in result if r['status']=='not_mapped']
        return {'production_modules':len(modules),'test_files':len(tests),'mapped_modules':len(modules)-len(gaps),'unmapped_modules':len(gaps),'potential_gaps':gaps[:limit],'mapping':result[:limit], 'truncated':len(result)>limit,'scan_limited':s.scan_limited,'limitation':'Static filename/import matching, not measured line/branch coverage; integration and dynamic tests may cover unmapped modules.'}

    def report(self, limit: int = 20) -> dict:
        bounded_int(limit,'limit',1,50)
        summary=self.summary(limit)
        deps=self.dependencies(limit)
        issues=self.issues(limit)
        gaps=self.test_gaps(limit)
        try:
            history=self.history(100,limit)
        except AuditError as e:
            history={'unavailable':str(e)}
        priorities=[]
        for p in gaps['potential_gaps'][:limit]:
            priorities.append({'action':'Review missing static test mapping','file':p})
        for item in issues['findings'][:limit]:
            priorities.append({'action':'Review '+item['rule'],'file':item['file'],'line':item['line']})
        return {'summary':summary,'dependencies':deps,'quality':issues,'test_mapping':gaps,'history':history,'priorities':priorities[:limit], 'limitation':'Read-only evidence report, not a certification or numerical health score. Each section is a fresh scan; avoid edits during an audit.'}
