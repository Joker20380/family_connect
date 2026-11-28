"""Static local-import evidence for staged source candidates; not runtime acceptance."""
import ast
import hashlib
from pathlib import PurePosixPath


def inspect_tree(files, entrypoint):
    modules = {}
    file_modules = {}
    for name in sorted(files):
        path = PurePosixPath(name)
        if path.suffix != '.py':
            continue
        parts = list(path.with_suffix('').parts)
        if parts[0] == 'src':
            parts.pop(0)
        if parts[-1] == '__init__':
            parts.pop()
        module = '.'.join(parts)
        modules[module] = name
        file_modules[name] = module
        if parts and parts[0] == 'scripts':
            modules['.'.join(parts[1:])] = name
    roots = {module.split('.')[0] for module in modules if module}
    pending = [entrypoint]
    seen, external, missing = {}, set(), set()
    dynamic, accesses, errors = [], [], []
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        if name not in files:
            missing.add(name)
            continue
        raw = files[name]
        seen[name] = hashlib.sha256(raw).hexdigest()
        try:
            tree = ast.parse(raw, filename=name)
        except (SyntaxError, ValueError) as error:
            errors.append(dict(file=name, kind=type(error).__name__, line=getattr(error, 'lineno', None)))
            continue
        module = file_modules.get(name, '')
        package = module if PurePosixPath(name).name == '__init__.py' else module.rpartition('.')[0]
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ''
                if node.level:
                    parts = package.split('.') if package else []
                    if node.level > len(parts):
                        missing.add(name + ':relative-import-beyond-package')
                        continue
                    base = '.'.join(parts[:len(parts) - node.level + 1] + ([base] if base else []))
                imports.append(base)
                imports.extend(base + '.' + alias.name for alias in node.names
                               if base + '.' + alias.name in modules)
            elif isinstance(node, ast.Call):
                called = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, 'attr', '')
                site = dict(file=name, line=node.lineno, call=called)
                if called in ('__import__', 'import_module', 'exec', 'eval', 'run_module', 'run_path'):
                    dynamic.append(site)
                if called in ('open', 'Path', 'read_text', 'read_bytes', 'load', 'load_file'):
                    accesses.append(site)
        for imported in imports:
            if imported in modules:
                pending.append(modules[imported])
                parts = imported.split('.')
                for length in range(1, len(parts)):
                    parent = modules.get('.'.join(parts[:length]))
                    if parent and PurePosixPath(parent).name == '__init__.py':
                        pending.append(parent)
            elif imported.split('.')[0] in roots:
                missing.add(imported)
            else:
                external.add(imported)
    return dict(entrypoint=entrypoint, files=seen, missing_local=sorted(missing),
        external_imports=sorted(external), parse_errors=errors, dynamic_code_sites=dynamic,
        file_access_sites=accesses, historical_deployment_identity_proven=False,
        application_ready=False, scope='STATIC_IMPORTS_ONLY_NO_EXECUTION')
