#!/usr/bin/env python3
"""Checagens estruturais de LaTeX/BibTeX. Nao substitui compilacao."""

import argparse
import re
from collections import Counter
from pathlib import Path


def strip_comments(source):
    result = []
    index = 0
    while index < len(source):
        char = source[index]
        if char == '\\':
            result.append(source[index:index + 2])
            index += 2
        elif char == '%':
            newline = source.find('\n', index)
            index = newline if newline >= 0 else len(source)
        else:
            result.append(char)
            index += 1
    return ''.join(result)


def brace_errors(source, name):
    errors = []
    stack = []
    for match in re.finditer(r'\\.|[{}]', source, re.DOTALL):
        value = match.group()
        if value == '{':
            stack.append(match.start())
        elif value == '}':
            if stack:
                stack.pop()
            else:
                errors.append(f'{name}: closing brace without opening brace')
    if stack:
        errors.append(f'{name}: {len(stack)} unclosed braces')
    return errors


def check(path):
    source = strip_comments(path.read_text(encoding='utf-8-sig'))
    bib_path = path.with_name('referencias.bib')
    bib = strip_comments(bib_path.read_text(encoding='utf-8-sig'))
    errors = brace_errors(source, path.name) + brace_errors(bib, bib_path.name)
    stack = []
    for match in re.finditer(r'\\(begin|end)\{([^}]+)\}', source):
        action, env = match.groups()
        if action == 'begin':
            stack.append(env)
        elif not stack or stack.pop() != env:
            errors.append(f'Environment mismatch: {env}')
    if stack:
        errors.append(f'Unclosed environments: {stack}')

    entries = re.findall(r'@\w+\s*\{\s*([^,\s]+)\s*,', bib)
    citations = {key.strip() for block in re.findall(r'\\cite\w*\{([^}]+)\}', source) for key in block.split(',')}
    missing = citations - set(entries)
    if missing:
        errors.append(f'Missing references: {sorted(missing)}')
    for key, count in Counter(entries).items():
        if count > 1:
            errors.append(f'Duplicate bibliography key: {key}')
    labels = re.findall(r'\\label\{([^}]+)\}', source)
    refs = set(re.findall(r'\\(?:ref|eqref|pageref)\{([^}]+)\}', source))
    if refs - set(labels):
        errors.append(f'Missing labels: {sorted(refs - set(labels))}')
    for label, count in Counter(labels).items():
        if count > 1:
            errors.append(f'Duplicate label: {label}')

    graphics = re.findall(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', source)
    for filename in graphics:
        if not (path.parent / filename).is_file():
            errors.append(f'Missing figure file: {filename}')

    # Caminhos do repositorio citados no texto (ex.: docs/evidencias/...).
    repo_root = next((parent for parent in path.parents if (parent / '.git').exists()), None)
    cited_paths = sorted({match.replace('\\_', '_').rstrip('/.')
                          for match in re.findall(r'docs/[A-Za-z0-9_\\\-/.]+', source)})
    if repo_root is not None:
        for cited in cited_paths:
            if not (repo_root / cited).exists():
                errors.append(f'Cited repository path missing: {cited}')

    templates = [name if name.endswith('.tex') else name + '.tex'
                 for name in re.findall(r'\\(?:include|input)\{([^}]+)\}', source)]
    if '\\documentclass[a4paper,12pt]{monografia}' in source:
        templates.append('monografia.cls')
    absent = [name for name in templates if not (path.parent / name).is_file()]
    print(f'Citations: {len(citations)}; bibliography entries: {len(entries)}; unresolved: {len(missing)}')
    chapter_count = len(re.findall(r'\\chapter\{', source))
    print(f'Chapters: {chapter_count}')
    print(f'Figure files: {len(graphics)}')
    print(f'Cited repository paths: {len(cited_paths)}'
          + ('' if repo_root is not None else ' (not checked: repository root not found)'))
    print(f'Approximate source words: {len(source.split())}')
    for error in errors:
        print('ERROR:', error)
    for name in absent:
        print('TEMPLATE MISSING:', name)
    print('Structural check:', 'FAIL' if errors else 'PASS (not a compilation)')
    return errors, absent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--require-templates', action='store_true')
    args = parser.parse_args()
    errors, absent = check(args.path.resolve())
    return 1 if errors or (args.require_templates and absent) else 0


if __name__ == '__main__':
    raise SystemExit(main())
