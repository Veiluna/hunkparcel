#!/usr/bin/env python3
"""Offline, dependency-free unified diff review parcels. MIT licensed."""
import argparse
import hashlib
from fnmatch import fnmatchcase
import json
import os
import tempfile
import re
import sys
from pathlib import Path

__version__ = "3.49.0"
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?:.*)$")


class DiffError(ValueError):
    """Invalid or unsupported input; never silently guess its meaning."""


def safe_path(value):
    if not value or value.startswith('/') or '\\' in value or ':' in value:
        raise DiffError('unsafe path: ' + repr(value))
    if any(part in ('', '.', '..') for part in value.split('/')):
        raise DiffError('unsafe path: ' + repr(value))
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise DiffError('control character in path')
    return value


def decode_path(raw):
    """Decode Git C-quoted UTF-8 paths, including octal-escaped bytes."""
    if not raw.startswith('"'):
        if '"' in raw:
            raise DiffError('unsupported quote in unquoted path')
        return raw
    if len(raw) < 2 or not raw.endswith('"'):
        raise DiffError('unterminated quoted path')
    raw = raw[1:-1]
    data = bytearray()
    i = 0
    escapes = {'a': 7, 'b': 8, 't': 9, 'n': 10, 'v': 11, 'f': 12, 'r': 13,
               '\\': 92, '"': 34}
    while i < len(raw):
        if raw[i] == '"':
            raise DiffError('unescaped quote within quoted path')
        if raw[i] != '\\':
            data.extend(raw[i].encode('utf-8'))
            i += 1
            continue
        i += 1
        if i == len(raw):
            raise DiffError('unfinished path escape')
        if raw[i] in escapes:
            data.append(escapes[raw[i]])
            i += 1
        elif re.match(r'[0-7]{3}', raw[i:i + 3]):
            number = int(raw[i:i + 3], 8)
            if number > 255:
                raise DiffError('invalid octal path byte')
            data.append(number)
            i += 3
        else:
            raise DiffError('unsupported path escape')
    return data.decode('utf-8')


def header_path(raw, prefix):
    atom = raw.split('\t', 1)[0]
    if atom == '/dev/null':
        return None
    value = decode_path(atom)
    if not value.startswith(prefix):
        raise DiffError('Git file header requires the ' + prefix + ' prefix')
    return safe_path(value[len(prefix):])


def git_paths(line):
    raw = line[len('diff --git '):]
    if raw.startswith('"'):
        first = re.match(r'"(?:\\.|[^"\\])*" ', raw)
        if not first:
            raise DiffError('unsupported Git path header')
        left = decode_path(first.group()[:-1])
        right = decode_path(raw[first.end():])
    else:
        candidates = []
        quoted = escaped = False
        for index, char in enumerate(raw):
            if escaped:
                escaped = False
                continue
            if quoted and char == '\\':
                escaped = True
            elif char == '"':
                quoted = not quoted
            elif not quoted and char == ' ' and raw[index + 1:].startswith(('b/', '"b/')):
                candidates.append(index)
        if len(candidates) != 1:
            raise DiffError('ambiguous Git path header; use quoted paths')
        split = candidates[0]
        left, right = decode_path(raw[:split]), decode_path(raw[split + 1:])
    if not left.startswith('a/') or not right.startswith('b/'):
        raise DiffError('Git headers must use a/ and b/ prefixes')
    return safe_path(left[2:]), safe_path(right[2:])


def range_offset(start, count):
    return start - 1 if count else start


def parse_diff(text, *, coordinates=False):
    """Parse strict ordinary unified/Git patch text, checking both hunk counts."""
    lines = text.replace('\r\n', '\n').split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    files = []
    current = None
    eof_lines = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('diff --git '):
            if current is not None:
                finish_file(current)
            old, new = git_paths(line)
            eof_lines = {}
            current = {'old_path': old, 'new_path': new, 'path': new or old,
                       'hunks': [], 'metadata': [], 'headers': False, 'git': True}
            files.append(current)
            i += 1
        elif line.startswith('--- '):
            if i + 1 >= len(lines) or not lines[i + 1].startswith('+++ '):
                raise DiffError('missing +++ file header')
            attaching_git = (current is not None and current.get('git') and
                             not current['headers'] and not current.get('binary'))
            old = header_path(line[4:], 'a/' if attaching_git else '')
            new = header_path(lines[i + 1][4:], 'b/' if attaching_git else '')
            if old is None and new is None:
                raise DiffError('both paths are /dev/null')
            if not attaching_git:
                if current is not None:
                    finish_file(current)
                eof_lines = {}
                current = {'hunks': [], 'metadata': [], 'headers': False, 'git': False}
                files.append(current)
            elif ((old is not None and old != current['old_path']) or
                  (new is not None and new != current['new_path'])):
                raise DiffError('Git header and file header paths disagree')
            elif (old is None and current['old_path'] not in (None, new) or
                  new is None and current['new_path'] not in (None, old)):
                raise DiffError('Git paths for an addition or deletion must identify one file')
            current.update(old_path=old, new_path=new, path=new or old, headers=True)
            i += 2
        elif line.startswith('@@'):
            if current is None or not current['headers']:
                raise DiffError('hunk without file headers')
            if current.get('binary'):
                raise DiffError('text hunks cannot follow binary metadata')
            match = HUNK.fullmatch(line)
            if not match:
                raise DiffError('unsupported or malformed hunk header')
            old_start, old_count, new_start, new_count = match.groups()
            old_start, new_start = int(old_start), int(new_start)
            old_count = int(old_count) if old_count is not None else 1
            new_count = int(new_count) if new_count is not None else 1
            if (old_count and not old_start) or (new_count and not new_start):
                raise DiffError('nonempty hunk range starts at zero')
            for side, start, count in (('old', old_start, old_count), ('new', new_start, new_count)):
                if current[side + '_path'] is None and (start != 0 or count != 0):
                    raise DiffError('absent file side has a nonempty or nonzero range')
                if side in eof_lines and range_offset(start, count) + count > eof_lines[side]:
                    raise DiffError('hunk range extends beyond EOF on ' + side + ' side')
            physical_header = i + 1
            body = []
            old_seen = new_seen = 0
            i += 1
            while i < len(lines):
                item = lines[i]
                if item == '\\ No newline at end of file':
                    if not body or body[-1] == item:
                        raise DiffError('misplaced no-newline marker')
                    owner = body[-1][0]
                    for side in (('old',) if owner == '-' else ('new',) if owner == '+' else ('old', 'new')):
                        if current.get(side + '_eof'):
                            raise DiffError('duplicate EOF marker on same side')
                        eof_lines[side] = old_start + old_seen - 1 if side == 'old' else new_start + new_seen - 1
                        current[side + '_eof'] = True
                    body.append(item)
                    i += 1
                    continue
                if old_seen == old_count and new_seen == new_count:
                    break
                if not item or item[0] not in ' +-':
                    raise DiffError('truncated hunk or unsupported content')
                for side in (('old',) if item[0] == '-' else ('new',) if item[0] == '+' else ('old', 'new')):
                    if current.get(side + '_eof'):
                        raise DiffError('content follows EOF marker on ' + side + ' side')
                old_seen += item[0] in ' -'
                new_seen += item[0] in ' +'
                if old_seen > old_count or new_seen > new_count:
                    raise DiffError('hunk line counts exceeded')
                body.append(item)
                i += 1
            if (old_seen, new_seen) != (old_count, new_count):
                raise DiffError('hunk line counts do not match header')
            if not any(item.startswith(('+', '-')) for item in body):
                raise DiffError('hunk contains no changed lines')
            if current['hunks']:
                previous = current['hunks'][-1]
                for side, start, count in (('old', old_start, old_count), ('new', new_start, new_count)):
                    prior_start, prior_count = previous[side + '_range']
                    if range_offset(start, count) < range_offset(prior_start, prior_count) + prior_count:
                        raise DiffError('overlapping or out-of-order hunks')
            current['hunks'].append({'index': len(current['hunks']) + 1,
                                     'old_range': [old_start, old_count],
                                     'new_range': [new_start, new_count],
                                     'header': line, 'lines': body})
            if coordinates:
                current['hunks'][-1]['physical_header'] = physical_header
        elif current is not None and re.fullmatch(r'index [0-9a-f]+\.\.[0-9a-f]+(?: [0-7]{6})?', line):
            current['metadata'].append(line)
            i += 1
        elif current is not None and re.fullmatch(r'(?:new file|deleted file) mode [0-7]{6}', line):
            operation = 'add' if line.startswith('new file') else 'delete'
            if current.get('file_operation') or current.get('operation') or 'old_mode' in current or 'new_mode' in current:
                raise DiffError('conflicting file operation metadata')
            if current['headers'] or current['hunks']:
                raise DiffError('file operation metadata after text content')
            if current['old_path'] != current['new_path']:
                raise DiffError('Git paths for an addition or deletion must identify one file')
            current['file_operation'] = operation
            current['old_path' if operation == 'add' else 'new_path'] = None
            current['metadata'].append(line)
            i += 1
        elif current is not None and re.fullmatch(r'(?:similarity|dissimilarity) index \d+%', line):
            percentage = int(line.rsplit(' ', 1)[1][:-1])
            if not 0 <= percentage <= 100:
                raise DiffError('similarity percentage out of range')
            current['metadata'].append(line)
            i += 1
        elif current is not None and re.fullmatch(r'(?:rename|copy) (?:from|to) .+', line):
            operation, side, raw = line.split(' ', 2)
            if current.get('file_operation'):
                raise DiffError('conflicting rename/copy and add/delete metadata')
            path = safe_path(decode_path(raw))
            if current.get('operation', operation) != operation:
                raise DiffError('mixed rename/copy metadata')
            field = operation + '_' + side
            if field in current:
                raise DiffError('duplicate rename/copy field')
            expected = current['old_path' if side == 'from' else 'new_path']
            if path != expected:
                raise DiffError('rename/copy path disagrees with Git header')
            current.update(operation=operation)
            current[field] = path
            current['metadata'].append(line)
            i += 1
        elif current is not None and (line == 'GIT binary patch' or
                                             line.startswith('Binary files ')):
            if current.get('binary') or current['hunks']:
                raise DiffError('mixed or duplicate binary entry')
            if line != 'GIT binary patch' and not re.fullmatch(r'Binary files .+ and .+ differ', line):
                raise DiffError('malformed binary metadata')
            current['binary'] = True
            if coordinates:
                current['binary_regions'] = [(i + 1, i + 1, 'header')]
            current['metadata'].append('Binary payload omitted (metadata only)')
            if line != 'GIT binary patch':
                current['metadata'].append(line)
                i += 1
            else:
                i += 1
                i, payload_lines = binary_end(lines, i, current.get('binary_regions'))
                current['metadata'].append('Git binary patch: {} opaque payload lines omitted'.format(payload_lines))
        elif current is not None and re.fullmatch(r'(?:old|new) mode [0-7]{6}', line):
            if current.get('file_operation'):
                raise DiffError('conflicting mode and add/delete metadata')
            side, _, mode = line.split(' ')
            field = side + '_mode'
            if field in current:
                raise DiffError('duplicate mode header')
            current[field] = mode
            current['metadata'].append(line)
            i += 1
        # PARSE_EXTENSIONS
        else:
            raise DiffError('unsupported diff line: ' + repr(line[:120]))
    if current is not None:
        finish_file(current)
    if not files:
        raise DiffError('input contains no diff entries')
    for number, entry in enumerate(files, 1):
        entry['file_index'] = number
        entry['added'] = sum(line.startswith('+') for h in entry['hunks'] for line in h['lines'])
        entry['deleted'] = sum(line.startswith('-') for h in entry['hunks'] for line in h['lines'])
        for hunk in entry['hunks']:
            hunk['id'] = str(number) + ':' + str(hunk['index'])
        for hunk in entry['hunks']:
            hunk['fingerprint'] = hashlib.sha256(('\n'.join(hunk['lines']) + '\n').encode('utf-8')).hexdigest()
        # PARSED_ENTRY
    return files


def finish_file(entry):
    validate_movement(entry)
    if ('old_mode' in entry) != ('new_mode' in entry):
        raise DiffError('incomplete mode change')
    if not entry['hunks']:
        if entry.get('operation'):
            return
        if entry.get('binary'):
            return
        if 'old_mode' in entry and 'new_mode' in entry:
            entry['mode_only'] = True
            return
        if any(m.startswith(('new file mode ', 'deleted file mode ')) for m in entry['metadata']):
            entry['empty_file'] = True
            return
        # FINISH_METADATA
        raise DiffError('entry has no supported text hunks: ' + entry['path'])


def select_files(files, args):
    if args.include:
        files = [f for f in files if any(fnmatchcase(f['path'], p) for p in args.include)]
    files = [f for f in files if not any(fnmatchcase(f['path'], p) for p in args.exclude)]
    universe = files
    constraints = []
    if args.select:
        requested = set()
        for value in args.select:
            path, separator, number = value.rpartition(':')
            if not separator or not number.isdecimal() or int(number) < 1:
                raise DiffError('--select expects PATH:POSITIVE_HUNK')
            requested.add((safe_path(path), int(number)))
        matched = set()
        for path, index in requested:
            occurrences = [h['id'] for f in universe if f['path'] == path
                           for h in f['hunks'] if h['index'] == index]
            if not occurrences:
                raise DiffError('selected hunk not found: ' + repr((path, index)))
            if len(occurrences) != 1:
                raise DiffError('ambiguous path:hunk selector: ' + repr((path, index)))
            matched.update(occurrences)
        constraints.append(matched)
    if args.locate:
        requested = set()
        for value in args.locate:
            parts = value.rsplit(':', 2)
            if len(parts) != 3 or parts[1] not in ('old', 'new') or not parts[2].isdecimal() or int(parts[2]) < 1:
                raise DiffError('--locate expects PATH:old|new:POSITIVE_LINE')
            requested.add((safe_path(parts[0]), parts[1], int(parts[2])))
        matched = set()
        for path, side, line in requested:
            occurrences = [h['id'] for f in universe if f['path'] == path for h in f['hunks']
                           if h[side + '_range'][0] <= line < sum(h[side + '_range'])]
            if not occurrences:
                raise DiffError('line locator not found: ' + repr((path, side, line)))
            matched.update(occurrences)
        constraints.append(matched)
    if args.fingerprints:
        requested = set()
        for line in args.fingerprints.read_bytes().decode('utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if not re.fullmatch(r'[0-9a-f]{64}', line):
                raise DiffError('invalid fingerprint line: ' + repr(line))
            requested.add(line)
        available = {h['fingerprint'] for f in universe for h in f['hunks']}
        if requested - available:
            raise DiffError('unknown fingerprints: ' + ', '.join(sorted(requested - available)))
        constraints.append({h['id'] for f in universe for h in f['hunks']
                            if h['fingerprint'] in requested})
    if constraints:
        matched = set.intersection(*constraints)
        files = [dict(f, hunks=[h for h in f['hunks'] if h['id'] in matched]) for f in files]
        files = [f for f in files if f['hunks']]
    for entry in files:
        entry['added'] = sum(line.startswith('+') for h in entry['hunks'] for line in h['lines'])
        entry['deleted'] = sum(line.startswith('-') for h in entry['hunks'] for line in h['lines'])
    return files


def render_stats(files, args):
    result = []
    for entry in files:
        result.append(f"{entry['path']}\t+{entry['added']}\t-{entry['deleted']}")
        if args.hunks:
            for h in entry['hunks']:
                result.append('  hunk {} old={},{} new={},{}'.format(
                    h['index'], *h['old_range'], *h['new_range']))
        # RENDER_HUNKS
    return '\n'.join(result) + ('\n' if result else '')


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('must be a positive integer')
    return number


def review_units(files, args):
    units = []
    for entry in files:
        for hunk in entry['hunks']:
            units.append({'path': entry['path'], 'entry': entry, 'hunk': hunk})
        if not entry['hunks']:
            units.append({'path': entry['path'], 'entry': entry, 'hunk': None})
        # METADATA_UNITS
    return units


def unit_text(unit, args):
    entry, hunk = unit['entry'], unit['hunk']
    if hunk is None:
        return 'File: ' + json.dumps(entry['path'], ensure_ascii=False) + '\nMetadata-only entry\n' + '\n'.join(entry['metadata']) + '\n'
    body = hunk['lines']
    if args.context is not None:
        body = trim_context(body, args.context)
    # TRIM_CONTEXT
    return ('File: ' + json.dumps(entry['path'], ensure_ascii=False) + '\n' +
            'Hunk: ' + hunk['id'] + ' old={},{} new={},{}\n'.format(
                *hunk['old_range'], *hunk['new_range']) +
            '\n'.join(entry['metadata']) + ('\n' if entry['metadata'] else '') +
            '--- ' + (entry['old_path'] or '/dev/null') + '\n' +
            '+++ ' + (entry['new_path'] or '/dev/null') + '\n' +
            hunk['header'] + '\n' + '\n'.join(body) + '\n')


def render_parcel(units, args, oversized=False):
    body = '\n'.join(unit_text(u, args) for u in units)
    marker = 'Oversized: ' + ('yes' if oversized else 'no') + '\n\n'
    if args.markdown:
        runs = re.findall(r'`+', body)
        fence = '`' * max(3, 1 + max((len(run) for run in runs), default=0))
        return '# hunkparcel review\n\n' + marker + fence + 'diff\n' + body + fence + '\n' 
    # RENDER_MARKDOWN
    return '# hunkparcel review\n\n' + marker + body


def make_parcels(files, args):
    units = review_units(files, args)
    if args.group_depth:
        groups = {}
        for unit in units:
            groups.setdefault(group_key(unit, args.group_depth), []).append(unit)
        units = [unit for group in groups.values() for unit in group]
    # GROUP_UNITS
    parcels = []
    pending = []

    def emit(items):
        content = render_parcel(items, args)
        oversized = args.budget is not None and len(content.encode('utf-8')) > args.budget
        if oversized:
            content = render_parcel(items, args, oversized=True)
        parcels.append({'number': len(parcels) + 1, 'content': content,
                        'bytes': len(content.encode('utf-8')), 'oversized': oversized,
                        'hunks': [u['hunk']['id'] for u in items if u['hunk'] is not None]})
        if args.group_depth:
            parcels[-1]['group'] = group_key(items[0], args.group_depth)
        # PARCEL_GROUP

    for unit in units:
        group_changed = False
        if pending and args.group_depth:
            group_changed = group_key(pending[0], args.group_depth) != group_key(unit, args.group_depth)
        # GROUP_CHANGED
        candidate = pending + [unit]
        if pending and (group_changed or (args.budget is not None and
                len(render_parcel(candidate, args).encode('utf-8')) > args.budget)):
            emit(pending)
            pending = []
        pending.append(unit)
    if pending:
        emit(pending)
    return parcels
def source_hash(text):
    return hashlib.sha256(text.replace('\r\n', '\n').encode('utf-8')).hexdigest()


def json_index(files, parcels, text):
    return {'schema': 1, 'version': __version__, 'source_sha256': source_hash(text),
            'files': files, 'parcels': parcels}
def export_parcels(directory, parcels, text, input_kind=None):
    # Exclusive mkdir protects all existing files, including empty directories.
    directory.mkdir(exist_ok=False)
    manifest = {'schema': 1, 'version': __version__, 'source_sha256': source_hash(text),
                'parcels': []}
    if input_kind is not None:
        manifest['input_kind'] = input_kind
    for parcel in parcels:
        name = 'parcel-{:04d}.md'.format(parcel['number'])
        data = parcel['content'].encode('utf-8')
        with (directory / name).open('xb') as stream:
            stream.write(data)
        manifest['parcels'].append({'file': name, 'bytes': len(data),
                                   'sha256': hashlib.sha256(data).hexdigest(),
                                   'oversized': parcel['oversized'], 'hunks': parcel['hunks']})
    with (directory / 'manifest.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    return manifest
def validate_movement(entry):
    operation = entry.get('operation')
    if operation and not all(operation + '_' + side in entry for side in ('from', 'to')):
        raise DiffError('incomplete rename/copy metadata')
def group_key(unit, depth):
    return '/'.join(unit['path'].split('/')[:depth])
def nonnegative(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError('must be nonnegative')
    return number


def trim_context(lines, count):
    """Keep original changes and adjacent context; expose every omission."""
    keep = set()
    for index, line in enumerate(lines):
        if line.startswith(('+', '-')):
            keep.update(range(max(0, index - count), min(len(lines), index + count + 1)))
        if line.startswith('\\'):
            keep.add(index)
            if index:
                keep.add(index - 1)
    result = []
    omitted = 0
    for index, line in enumerate(lines):
        if index in keep:
            if omitted:
                result.append('[... {} context lines omitted ...]'.format(omitted))
                omitted = 0
            result.append(line)
        else:
            omitted += 1
    if omitted:
        result.append('[... {} context lines omitted ...]'.format(omitted))
    return result
def require_hash(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
        raise DiffError('invalid ' + label)


def verify_export(directory):
    manifest_path = directory / 'manifest.json'
    if directory.is_symlink() or manifest_path.is_symlink():
        raise DiffError('symlinked package or manifest is not allowed')
    manifest = strict_json(manifest_path.read_bytes().decode('utf-8'))
    if not isinstance(manifest, dict) or type(manifest.get('schema')) is not int or manifest['schema'] != 1:
        raise DiffError('unsupported manifest schema')
    if not isinstance(manifest.get('version'), str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', manifest['version']):
        raise DiffError('missing or invalid exporter version')
    require_hash(manifest.get('source_sha256'), 'source hash')
    entries = manifest.get('parcels')
    if not isinstance(entries, list):
        raise DiffError('manifest parcels must be an array')
    expected = {'manifest.json'}
    seen_hunks = set()
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise DiffError('manifest parcel must be an object')
        name = entry.get('file')
        if name != 'parcel-{:04d}.md'.format(number):
            raise DiffError('unsafe or unexpected parcel name: ' + repr(name))
        require_hash(entry.get('sha256'), 'parcel hash')
        size = entry.get('bytes')
        if type(size) is not int or size < 0:
            raise DiffError('invalid parcel byte count')
        if type(entry.get('oversized')) is not bool:
            raise DiffError('invalid oversized marker')
        ids = entry.get('hunks')
        if not isinstance(ids, list) or not all(isinstance(x, str) and re.fullmatch(r'[1-9][0-9]*:[1-9][0-9]*', x) for x in ids):
            raise DiffError('invalid parcel hunk list')
        if len(ids) != len(set(ids)) or seen_hunks.intersection(ids):
            raise DiffError('duplicate hunk occurrence in manifest')
        seen_hunks.update(ids)
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise DiffError('missing or unsafe parcel: ' + name)
        data = path.read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise DiffError('parcel hash or byte count mismatch: ' + name)
        expected_marker = b'# hunkparcel review\n\nOversized: ' + (b'yes' if entry['oversized'] else b'no') + b'\n\n'
        if not data.startswith(expected_marker):
            raise DiffError('parcel oversized marker disagrees with manifest: ' + name)
        expected.add(name)
    actual = {path.name for path in directory.iterdir()}
    if actual != expected:
        raise DiffError('unexpected package entries: ' + ', '.join(sorted(actual - expected)))
    return {'verified': True, 'verification_scope': 'parcel-bytes-and-declared-metadata',
            'parcels': len(entries), 'source_sha256': manifest['source_sha256']}


def coverage_report(files, text, path):
    ledger = strict_json(path.read_bytes().decode('utf-8'))
    if not isinstance(ledger, dict) or type(ledger.get('schema')) is not int or ledger['schema'] != 1:
        raise DiffError('unsupported coverage schema')
    require_hash(ledger.get('source_sha256'), 'coverage source hash')
    if ledger['source_sha256'] != source_hash(text):
        raise DiffError('coverage source hash does not match this diff')
    reviewed = ledger.get('reviewed')
    if not isinstance(reviewed, list) or not all(isinstance(value, str) for value in reviewed):
        raise DiffError('reviewed must be an array of occurrence IDs')
    reviewed_set = set(reviewed)
    if len(reviewed) != len(reviewed_set):
        raise DiffError('duplicate reviewed occurrence ID')
    ids = [h['id'] for f in files for h in f['hunks']]
    unknown = reviewed_set - set(ids)
    if unknown:
        raise DiffError('unknown reviewed IDs: ' + ', '.join(sorted(unknown)))
    missing = [value for value in ids if value not in reviewed_set]
    return {'schema': 1, 'source_sha256': source_hash(text), 'total_hunks': len(ids),
            'reviewed_hunks': len(reviewed), 'unreviewed': missing,
            'metadata_only_files': [f['path'] for f in files if not f['hunks']],
            'complete': not missing}

def coverage_template(files, text):
    """List every source occurrence for review without attesting any review."""
    summary = []
    for entry in files:
        item = {key: value for key, value in entry.items() if key != 'hunks'}
        item['hunks'] = []
        for hunk in entry['hunks']:
            occurrence = {key: value for key, value in hunk.items() if key != 'lines'}
            occurrence['added'] = sum(line.startswith('+') for line in hunk['lines'])
            occurrence['deleted'] = sum(line.startswith('-') for line in hunk['lines'])
            item['hunks'].append(occurrence)
        summary.append(item)
    return {'schema': 1, 'source_sha256': source_hash(text), 'reviewed': [],
            'source_summary': {'total_hunks': sum(len(f['hunks']) for f in files),
                               'files': summary,
                               'metadata_only_files': [f['path'] for f in files if not f['hunks']]}}

def binary_end(lines, index, regions=None):
    """Check Git base85 block framing without decoding or applying the delta."""
    blocks = payload_lines = 0
    alphabet = set('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~')
    while index < len(lines) and re.fullmatch(r'(?:literal|delta) \d+', lines[index]):
        blocks += 1
        if blocks > 2:
            raise DiffError('Git binary patch has more than two blocks')
        if regions is not None:
            regions.append((index + 1, index + 1, 'header'))
        index += 1
        start = index
        while index < len(lines) and lines[index] != '':
            row = lines[index]
            lead = row[0]
            length = ord(lead) - ord('A') + 1 if 'A' <= lead <= 'Z' else ord(lead) - ord('a') + 27 if 'a' <= lead <= 'z' else 0
            if (not length or len(row) != 1 + ((length + 3) // 4) * 5 or
                    any(char not in alphabet for char in row[1:])):
                raise DiffError('malformed Git binary payload row or missing block separator')
            index += 1
        if index == start or index == len(lines):
            raise DiffError('Git binary block is empty or missing its blank terminator')
        payload_lines += index - start
        if regions is not None:
            regions.extend([(start + 1, index, 'payload'), (index + 1, index + 1, 'separator')])
        index += 1
    if not blocks:
        raise DiffError('Git binary patch has no literal/delta block')
    return index, payload_lines


def strict_json(text):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise DiffError('duplicate JSON object key: ' + key)
            result[key] = value
        return result

    def invalid_constant(value):
        raise DiffError('nonstandard JSON constant: ' + value)

    return json.loads(text, object_pairs_hook=unique_object, parse_constant=invalid_constant)


# Built-in example is synthetic; it does not claim any real repository result.
DEMO_DIFF = 'diff --git a/src/app.py b/src/app.py\n--- a/src/app.py\n+++ b/src/app.py\n@@ -1,2 +1,2 @@\n-old_synthetic\n+new_synthetic\n context_synthetic\n@@ -9,0 +10,2 @@\n+extra_synthetic\n+more_synthetic\ndiff --git a/src/helper.py b/src/helper.py\n--- a/src/helper.py\n+++ b/src/helper.py\n@@ -1,2 +1,2 @@\n-old_synthetic\n+new_synthetic\n context_synthetic\ndiff --git a/docs/old.md b/docs/old.md\n--- a/docs/old.md\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-removed_synthetic\n-again_synthetic\ndiff --git a/assets/icon.bin b/assets/icon.bin\nBinary files a/assets/icon.bin and b/assets/icon.bin differ\ndiff --git a/scripts/run b/scripts/run\nold mode 100644\nnew mode 100755\ndiff --git a/empty.txt b/empty.txt\nnew file mode 100644\n'


def workload_rows(files):
    """Keep source occurrence identity; binary counts remain unknown."""
    return [{'file_index': f['file_index'], 'path': f['path'],
             'added': None if f.get('binary') else f['added'],
             'deleted': None if f.get('binary') else f['deleted'],
             'changed': None if f.get('binary') else f['added'] + f['deleted'],
             'hunks': len(f['hunks'])} for f in files]


def analyze_file_workload(files, args):
    return {'files': workload_rows(files)}



def analysis_scope(files, args):
    filtered = bool(args.include or args.exclude or args.select or args.locate or args.fingerprints)
    return {'kind': 'filtered-selected' if filtered else 'full-source',
            'file_occurrence_ids': [entry['file_index'] for entry in files],
            'hunk_occurrence_ids': [hunk['id'] for entry in files for hunk in entry['hunks']]}


def analysis_report(files, args, text):
    rows = workload_rows(files)
    modes = list(dict.fromkeys(args.analyze or ['file-workload']))
    report = {'schema': 1, 'version': __version__,
              'input_kind': 'synthetic-demo' if args.demo else 'user-diff',
              'source_sha256': source_hash(text),
              'scope': analysis_scope(files, args),
              'source_sha256_basis': 'UTF-8-input-with-CRLF-normalized-to-LF',
              'file_occurrences': len(files),
              'text_hunks': sum(len(f['hunks']) for f in files),
              'known_added': sum(r['added'] for r in rows if r['added'] is not None),
              'known_deleted': sum(r['deleted'] for r in rows if r['deleted'] is not None),
              'unknown_binary_files': sum(r['changed'] is None for r in rows),
              'human_review': 'not_recorded',
              'analyses': {mode: ANALYZERS[mode](files, args) for mode in modes},
              'next_steps': ['git diff --no-ext-diff --no-color --no-textconv > change.diff',
                             'python hunkparcel.py change.diff --analyze file-workload',
                             'python hunkparcel.py change.diff --coverage-template > review.json'],
              'note': 'Analysis is not human review. Binary changed-line counts are unknown.'}
    return report




def analyze_directory_workload(files, args):
    return grouped_workload(files, lambda path: path.rpartition('/')[0] or '.')


def grouped_workload(files, key):
    groups = {}
    for row in workload_rows(files):
        name = key(row['path'])
        group = groups.setdefault(name, {'group': name, 'file_occurrences': 0,
                                        'known_added': 0, 'known_deleted': 0,
                                        'unknown_binary_files': 0})
        group['file_occurrences'] += 1
        if row['changed'] is None:
            group['unknown_binary_files'] += 1
        else:
            group['known_added'] += row['added']
            group['known_deleted'] += row['deleted']
    return {'groups': [groups[name] for name in sorted(groups)]}



def analyze_extension_workload(files, args):
    def extension(path):
        name = path.rsplit('/', 1)[-1]
        return '.' + name.rsplit('.', 1)[-1] if '.' in name[1:] else '(none)'
    return grouped_workload(files, extension)



def change_type(entry):
    if entry.get('operation'):
        return entry['operation']
    if entry['old_path'] is None:
        return 'add'
    if entry['new_path'] is None:
        return 'delete'
    if entry.get('binary'):
        return 'binary'
    if not entry['hunks']:
        return 'mode'
    return 'modify'


def analyze_change_types(files, args):
    counts = {}
    for entry in files:
        kind = change_type(entry)
        counts[kind] = counts.get(kind, 0) + 1
    return {'counts': counts, 'denominator': len(files),
            'files': [{'file_index': f['file_index'], 'path': f['path'],
                       'type': change_type(f), 'binary': bool(f.get('binary'))} for f in files]}



def hunk_rows(files):
    rows = []
    for entry in files:
        for hunk in entry['hunks']:
            added = sum(line.startswith('+') for line in hunk['lines'])
            deleted = sum(line.startswith('-') for line in hunk['lines'])
            context = sum(line.startswith(' ') for line in hunk['lines'])
            rows.append({'id': hunk['id'], 'file_index': entry['file_index'],
                         'path': entry['path'], 'hunk_index': hunk['index'],
                         'added': added, 'deleted': deleted, 'changed': added + deleted,
                         'context': context, 'old_range': hunk['old_range'],
                         'new_range': hunk['new_range']})
    return rows


def analyze_hunk_sizes(files, args):
    counts = {}
    for row in hunk_rows(files):
        size = row['changed']
        counts[size] = counts.get(size, 0) + 1
    return {'unit': 'added-plus-deleted-lines',
            'buckets': [{'changed': size, 'hunks': counts[size]} for size in sorted(counts)]}



def analyze_hunk_bias(files, args):
    rows = hunk_rows(files)
    for row in rows:
        row['bias'] = ('balanced' if row['added'] == row['deleted'] else
                       'addition-heavy' if row['added'] > row['deleted'] else 'deletion-heavy')
        row['addition_share'] = row['added'] / row['changed']
    return {'hunks': rows, 'denominator': 'added-plus-deleted-lines'}



def analyze_context_share(files, args):
    rows = hunk_rows(files)
    for row in rows:
        row['body_lines'] = row['changed'] + row['context']
        row['context_share'] = row['context'] / row['body_lines']
    total = sum(row['body_lines'] for row in rows)
    context = sum(row['context'] for row in rows)
    return {'hunks': rows, 'context_lines': context, 'body_lines': total,
            'context_share': context / total if total else None,
            'excludes': ['headers', 'no-newline-markers']}



def analyze_largest_hunks(files, args):
    rows = sorted(hunk_rows(files), key=lambda row: (-row['changed'], row['file_index'], row['hunk_index']))
    return {'hunks': [dict(row, rank=index) for index, row in enumerate(rows, 1)],
            'ordering': 'changed-descending-then-source-occurrence'}



def analyze_mixed_hunks(files, args):
    return {'hunks': [row for row in hunk_rows(files) if row['added'] and row['deleted']]}



def analyze_addition_hunks(files, args):
    return {'hunks': [row for row in hunk_rows(files) if row['added'] and not row['deleted']]}



def analyze_deletion_hunks(files, args):
    return {'hunks': [row for row in hunk_rows(files) if row['deleted'] and not row['added']]}



def analyze_large_hunks(files, args):
    threshold = 20 if args.hunk_threshold is None else args.hunk_threshold
    return {'threshold': threshold, 'comparison': 'strictly-greater-than',
            'hunks': [row for row in hunk_rows(files) if row['changed'] > threshold]}



def analyze_path_depths(files, args):
    groups = {}
    for entry in files:
        depth = entry['path'].count('/')
        groups[depth] = groups.get(depth, 0) + 1
    return {'definition': 'parent-directory-components; root-file-is-zero',
            'buckets': [{'depth': depth, 'file_occurrences': groups[depth]} for depth in sorted(groups)]}



def analyze_changed_lines(files, args):
    locations = []
    for entry in files:
        for hunk in entry['hunks']:
            old, new = hunk['old_range'][0], hunk['new_range'][0]
            for line in hunk['lines']:
                if line.startswith('-'):
                    locations.append({'id': hunk['id'], 'file_index': entry['file_index'],
                                      'path': entry['old_path'], 'side': 'old', 'line': old})
                elif line.startswith('+'):
                    locations.append({'id': hunk['id'], 'file_index': entry['file_index'],
                                      'path': entry['new_path'], 'side': 'new', 'line': new})
                old += line.startswith((' ', '-'))
                new += line.startswith((' ', '+'))
    return {'locations': locations, 'contains_line_text': False}



def analyze_duplicate_hunks(files, args):
    groups = {}
    for entry in files:
        for hunk in entry['hunks']:
            groups.setdefault(hunk['fingerprint'], []).append(
                {'id': hunk['id'], 'file_index': entry['file_index'], 'path': entry['path'],
                 'old_range': hunk['old_range'], 'new_range': hunk['new_range']})
    return {'groups': [{'fingerprint': fingerprint, 'occurrences': rows}
                       for fingerprint, rows in sorted(groups.items())
                       if len({row['path'] for row in rows}) > 1],
            'fingerprint_basis': 'UTF-8-hunk-body-with-CRLF-normalized-to-LF-and-final-LF',
            'meaning': 'equal-normalized-hunk-body-not-semantic-equivalence-or-reviewed-status'}



def analyze_metadata_files(files, args):
    return {'files': [{'file_index': f['file_index'], 'path': f['path'],
                       'type': change_type(f), 'binary': bool(f.get('binary')),
                       'changed': None if f.get('binary') else 0}
                      for f in files if not f['hunks']],
            'note': 'Metadata requires separate review; it is not a text hunk.'}



def analyze_hunk_gaps(files, args):
    gaps = []
    for entry in files:
        for prior, current in zip(entry['hunks'], entry['hunks'][1:]):
            row = {'file_index': entry['file_index'], 'path': entry['path'],
                   'previous_id': prior['id'], 'next_id': current['id']}
            for side in ('old', 'new'):
                start, count = prior[side + '_range']
                next_start, next_count = current[side + '_range']
                row[side + '_gap'] = range_offset(next_start, next_count) - range_offset(start, count) - count
            gaps.append(row)
    return {'gaps': gaps, 'meaning': 'unrepresented-lines-between-hunk-ranges-not-verified-unchanged-content'}



def analyze_change_budget(files, args):
    limit = 100 if args.max_changed_lines is None else args.max_changed_lines
    rows = workload_rows(files)
    known = sum(row['changed'] for row in rows if row['changed'] is not None)
    unknown = sum(row['changed'] is None for row in rows)
    status = 'exceeded' if known > limit else 'unknown' if unknown else 'passed'
    return {'limit': limit, 'known_changed_lines': known, 'unknown_binary_files': unknown,
            'status': status, 'passed': status == 'passed',
            'gate_scope': analysis_scope(files, args),
            'note': 'Unknown binary workload blocks a passing gate; selectors narrow scope.'}



def analyze_handoff(files, args):
    ranked = analyze_largest_hunks(files, args)['hunks']
    return {'files': workload_rows(files), 'priority_hunks': ranked,
            'metadata_only': analyze_metadata_files(files, args)['files'],
            'duplicate_groups': analyze_duplicate_hunks(files, args)['groups'],
            'human_review': 'not_recorded', 'contains_patch_body': False,
            'fingerprint_basis': 'UTF-8-hunk-body-with-CRLF-normalized-to-LF-and-final-LF',
            'reviewer_actions': ['Inspect priority_hunks using source occurrence IDs and old/new ranges.',
                                 'Inspect binary, mode, rename/copy and empty-file metadata separately.',
                                 'Record actual review in the full-source coverage ledger.'],
            'privacy_scope': 'omits-body-header-and-raw-metadata; retains-paths-counts-ranges-and-fingerprints'}


# GROWTH_HELPERS
ANALYZERS = {
    'file-workload': analyze_file_workload,
    'directory-workload': analyze_directory_workload,
    'extension-workload': analyze_extension_workload,
    'change-types': analyze_change_types,
    'hunk-sizes': analyze_hunk_sizes,
    'hunk-bias': analyze_hunk_bias,
    'context-share': analyze_context_share,
    'largest-hunks': analyze_largest_hunks,
    'mixed-hunks': analyze_mixed_hunks,
    'addition-hunks': analyze_addition_hunks,
    'deletion-hunks': analyze_deletion_hunks,
    'large-hunks': analyze_large_hunks,
    'path-depths': analyze_path_depths,
    'changed-lines': analyze_changed_lines,
    'duplicate-hunks': analyze_duplicate_hunks,
    'metadata-files': analyze_metadata_files,
    'hunk-gaps': analyze_hunk_gaps,
    'change-budget': analyze_change_budget,
    'handoff': analyze_handoff,
}

# Saved named grouping policies; grouping is not a review assertion.
POLICY_FIELDS = {'exclude_prefix', 'min_hunks', 'max_changed', 'min_changed', 'kind', 'suffix', 'path', 'prefix'}
POLICY_DEMO_GROUPS = [{'name': 'source', 'prefix': 'src/'},
                      {'name': 'overlap', 'prefix': 'src/app'}]


def load_document(path):
    return strict_json(path.read_bytes().decode('utf-8'))


def policy_validate(policy):
    if not isinstance(policy, dict) or set(policy) != {'schema', 'groups'}:
        raise DiffError('policy requires schema and groups only')
    if type(policy['schema']) is not int or policy['schema'] != 1:
        raise DiffError('unsupported policy schema')
    if not isinstance(policy['groups'], list):
        raise DiffError('policy groups must be an array')
    names = set()
    for rule in policy['groups']:
        if not isinstance(rule, dict) or not {'name'} < set(rule) or set(rule) - POLICY_FIELDS - {'name'}:
            raise DiffError('invalid policy group fields')
        name = rule['name']
        if not isinstance(name, str) or not name.strip() or any(ord(c) < 32 or ord(c) == 127 for c in name):
            raise DiffError('group name must be nonempty printable text')
        if name in names:
            raise DiffError('duplicate group name')
        names.add(name)
        if 'prefix' in rule:
            policy_path(rule['prefix'], prefix=True)
        if 'path' in rule:
            policy_path(rule['path'])
        if 'suffix' in rule and (not isinstance(rule['suffix'], str) or not rule['suffix'] or any(ord(c) < 32 for c in rule['suffix'])):
            raise DiffError('suffix must be nonempty printable text')
        if 'kind' in rule and rule['kind'] not in ['binary', 'rename', 'copy', 'mode', 'add', 'delete', 'modify']:
            raise DiffError('unsupported file kind')
        if 'min_changed' in rule:
            policy_limit(rule['min_changed'])
        if 'max_changed' in rule:
            policy_limit(rule['max_changed'])
        if 'min_changed' in rule and 'max_changed' in rule and rule['min_changed'] > rule['max_changed']:
            raise DiffError('minimum changed lines exceeds maximum')
        if 'min_hunks' in rule:
            policy_limit(rule['min_hunks'])
        if 'exclude_prefix' in rule:
            policy_path(rule['exclude_prefix'], prefix=True)
        # POLICY_VALIDATE
    return policy


def policy_path(value, prefix=False):
    if not isinstance(value, str):
        raise DiffError('path selector must be a string')
    safe_path(value[:-1] if prefix and value.endswith('/') else value)


def policy_limit(value):
    if type(value) is not int or value < 0:
        raise DiffError('policy threshold must be a nonnegative integer')


def policy_match(row, rule):
    checks = []
    if 'prefix' in rule:
        checks.append(row['path'].startswith(rule['prefix']))
    if 'path' in rule:
        checks.append(row['path'] == rule['path'])
    if 'suffix' in rule:
        checks.append(row['path'].endswith(rule['suffix']))
    if 'kind' in rule:
        checks.append(row['kind'] == rule['kind'])
    if 'min_changed' in rule:
        checks.append(None if row['changed'] is None else row['changed'] >= rule['min_changed'])
    if 'max_changed' in rule:
        checks.append(None if row['changed'] is None else row['changed'] <= rule['max_changed'])
    if 'min_hunks' in rule:
        checks.append(row['hunks'] >= rule['min_hunks'])
    if 'exclude_prefix' in rule:
        checks.append(not row['path'].startswith(rule['exclude_prefix']))
    # POLICY_MATCH
    if False in checks:
        return False
    return None if None in checks else True


def group_report(files, text, policy, input_kind):
    policy_validate(policy)
    rows = workload_rows(files)
    for row, entry in zip(rows, files):
        row['kind'] = change_type(entry)
        row['groups'] = []
        row['unknown_groups'] = []
    groups = []
    for rule in policy['groups']:
        hits, unknown = [], []
        for row in rows:
            result = policy_match(row, rule)
            if result is True:
                hits.append(row['file_index'])
                row['groups'].append(rule['name'])
            elif result is None:
                unknown.append(row['file_index'])
                row['unknown_groups'].append(rule['name'])
        group = {'name': rule['name'], 'file_occurrence_ids': hits,
                 'unknown_occurrence_ids': unknown}
        selected = [r for r in rows if r['file_index'] in hits]
        group['summary'] = {'file_occurrences': len(selected),
                            'text_hunks': sum(r['hunks'] for r in selected),
                            'known_changed_lines': sum(r['changed'] for r in selected if r['changed'] is not None),
                            'unknown_changed_occurrences': sum(r['changed'] is None for r in selected)}
        # POLICY_GROUP
        groups.append(group)
    return {'schema': 1, 'artifact_kind': 'hunkparcel-groups', 'version': __version__,
            'source_sha256': source_hash(text), 'input_kind': input_kind,
            'scope': 'full-source', 'policy': policy, 'files': rows, 'groups': groups,
            'unassigned': [r['file_index'] for r in rows if not r['groups']],
            'overlap': [r['file_index'] for r in rows if len(r['groups']) > 1],
            'human_review': 'not_recorded', 'contains_patch_body': False,
            'privacy_scope': 'retains paths, group labels and counts; omits patch bodies'}


def major_arguments(parser):
    parser.add_argument('--policy', type=Path, help='JSON named grouping policy; full source only')
    parser.add_argument('--group-demo', action='store_true', help='self-contained synthetic grouping example')
    parser.add_argument('--fail-unassigned', action='store_true', help='exit 1 if any file occurrence has no known group')
    parser.add_argument('--save-index', type=Path, metavar='NEW_FILE', help='save a body-free grouping revision index; refuses existing files')
    parser.add_argument('--compare-index', nargs=2, type=Path, metavar=('BEFORE', 'AFTER'), help='compare independent full-source indexes offline')
    parser.add_argument('--revision-demo', action='store_true', help='synthetic cross-revision index comparison')
    parser.add_argument('--fail-new-unassigned', action='store_true', help='comparison gate: new or unknown unassigned status exits 1')
    parser.add_argument('--index-markdown', action='store_true', help='comparison only: safe Markdown handoff to stdout')
    # MAJOR_ARGUMENTS


def major_run(args):
    active = args.policy is not None or args.group_demo
    active = active or args.fail_unassigned
    active = active or args.save_index is not None or args.compare_index is not None or args.revision_demo
    active = active or args.fail_new_unassigned
    active = active or args.index_markdown
    # MAJOR_ACTIVE
    if not active:
        return None
    incompatible = any((args.demo, args.analyze, args.verify, args.coverage,
                        args.coverage_template, args.output, args.json, args.markdown,
                        args.hunks, args.include, args.exclude, args.select, args.locate,
                        args.fingerprints, args.budget is not None,
                        args.group_depth is not None, args.context is not None,
                        args.hunk_threshold is not None, args.max_changed_lines is not None))
    if incompatible:
        raise DiffError('group/index operations cannot combine with legacy options')
    if args.compare_index is not None or args.revision_demo:
        if args.diff is not None or args.policy is not None or args.group_demo or args.save_index is not None or args.fail_unassigned or (args.compare_index is not None and args.revision_demo):
            raise DiffError('index comparison is standalone')
        left, right = revision_demo() if args.revision_demo else [load_document(p) for p in args.compare_index]
        report = compare_indexes(left, right)
        code = 0
        if args.fail_new_unassigned:
            passed = not report['new_unassigned_paths'] and not report['unknown_assignment_paths']
            report['new_unassigned_gate'] = {'passed': passed, 'unknown_blocks': True}
            code = 0 if passed else 1
        if args.index_markdown:
            sys.stdout.write(index_markdown(report))
            return code
        # COMPARE_CLI
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        return code
    if args.fail_new_unassigned and not (args.compare_index is not None or args.revision_demo):
        raise DiffError('--fail-new-unassigned requires index comparison')
    if args.index_markdown and not (args.compare_index is not None or args.revision_demo):
        raise DiffError('--index-markdown requires index comparison')
    # MAJOR_STANDALONE
    if args.group_demo:
        if args.diff is not None or args.policy is not None:
            raise DiffError('--group-demo is standalone')
        text = DEMO_DIFF
        policy = {'schema': 1, 'groups': POLICY_DEMO_GROUPS}
    else:
        if args.diff is None or args.policy is None:
            raise DiffError('grouping requires a diff and --policy')
        text = (sys.stdin.buffer.read() if args.diff == '-' else Path(args.diff).read_bytes()).decode('utf-8')
        policy = load_document(args.policy)
    files = parse_diff(text)
    report = group_report(files, text, policy, 'synthetic-demo' if args.group_demo else 'user-diff')
    code = 0
    if args.fail_unassigned:
        report['unassigned_gate'] = {'passed': not report['unassigned'], 'scope': 'full-source',
                                     'unknown_counts_as_unassigned': True}
        code = 1 if report['unassigned'] else 0
    if args.save_index is not None:
        index = build_index(files, report)
        save_new_document(args.save_index, index)
        report = index
    # MAJOR_REPORT
    sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return code


POLICY_DEMO_GROUPS.append({'name': 'exact', 'path': 'src/app.py'})

POLICY_DEMO_GROUPS.append({'name': 'python', 'suffix': '.py'})

POLICY_DEMO_GROUPS.append({'name': 'binary', 'kind': 'binary'})

POLICY_DEMO_GROUPS.append({'name': 'large', 'min_changed': 3})

POLICY_DEMO_GROUPS.append({'name': 'small', 'prefix': 'src/', 'max_changed': 2})

POLICY_DEMO_GROUPS.append({'name': 'multi', 'min_hunks': 2})

POLICY_DEMO_GROUPS.append({'name': 'source-except-helper', 'prefix': 'src/', 'exclude_prefix': 'src/helper'})

INDEX_FIELDS = {'file_index', 'path', 'fingerprint', 'groups'}
COMPARE_METRICS = []


def build_index(files, report):
    rows = []
    for entry, grouped in zip(files, report['files']):
        content = {'hunks': [h['fingerprint'] for h in entry['hunks']],
                   'metadata': entry['metadata'], 'old_path': entry['old_path'],
                   'new_path': entry['new_path']}
        fingerprint = hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
        row = {'file_index': entry['file_index'], 'path': entry['path'],
               'fingerprint': fingerprint, 'groups': grouped['groups'],
               'unknown_groups': grouped['unknown_groups']}
        row['kind'] = grouped['kind']
        row['added'] = grouped['added']
        row['deleted'] = grouped['deleted']
        row['hunks'] = grouped['hunks']
        # INDEX_ROW
        rows.append(row)
    return {'schema': 1, 'artifact_kind': 'hunkparcel-index', 'version': __version__,
            'source_sha256': report['source_sha256'], 'input_kind': report['input_kind'],
            'scope': 'full-source', 'policy': report['policy'], 'files': rows,
            'human_review': 'not_recorded', 'contains_patch_body': False,
            'fingerprint_basis': 'sha256-canonical-json-of-hunk-body-fingerprints-metadata-and-paths',
            'privacy_scope': 'paths and group labels remain; patch bodies and raw metadata omitted'}


def index_validate(document):
    if not isinstance(document, dict) or document.get('artifact_kind') != 'hunkparcel-index':
        raise DiffError('expected a HunkParcel index artifact')
    if type(document.get('schema')) is not int or document['schema'] != 1:
        raise DiffError('unsupported index schema')
    if document.get('scope') != 'full-source' or not isinstance(document.get('files'), list):
        raise DiffError('index requires full-source files')
    require_hash(document.get('source_sha256'), 'source_sha256')
    if 'policy' in document:
        policy_validate(document['policy'])
    seen = set()
    for row in document['files']:
        if not isinstance(row, dict) or not {'file_index', 'path', 'fingerprint'} <= set(row):
            raise DiffError('invalid index row')
        if type(row['file_index']) is not int or row['file_index'] < 1 or row['file_index'] in seen:
            raise DiffError('invalid or duplicate file occurrence ID')
        seen.add(row['file_index'])
        policy_path(row['path'])
        require_hash(row['fingerprint'], 'fingerprint')
        if 'groups' in row and (not isinstance(row['groups'], list) or
                                any(not isinstance(n, str) or not n for n in row['groups']) or
                                len(set(row['groups'])) != len(row['groups'])):
            raise DiffError('invalid index group names')
        if 'unknown_groups' in row and (not isinstance(row['unknown_groups'], list) or
                any(not isinstance(n, str) or not n for n in row['unknown_groups']) or
                len(set(row['unknown_groups'])) != len(row['unknown_groups'])):
            raise DiffError('invalid index unknown-group names')
        if 'kind' in row and row['kind'] not in ['binary', 'rename', 'copy', 'mode', 'add', 'delete', 'modify']:
            raise DiffError('invalid index file kind')
        if 'added' in row and row['added'] is not None:
            policy_limit(row['added'])
        if 'deleted' in row and row['deleted'] is not None:
            policy_limit(row['deleted'])
        if 'hunks' in row and row['hunks'] is not None:
            policy_limit(row['hunks'])
        # INDEX_VALIDATE
    return document


def membership_state(row, name):
    if name in row.get('groups', []):
        return 'assigned'
    if name in row.get('unknown_groups', []):
        return 'unknown'
    if 'groups' not in row or 'unknown_groups' not in row:
        return 'unknown'
    return 'unassigned'


def membership_changes(before, after):
    names = sorted(set(before.get('groups', [])) | set(after.get('groups', [])) |
                   set(before.get('unknown_groups', [])) | set(after.get('unknown_groups', [])))
    if 'groups' not in before or 'groups' not in after:
        return {'status': 'unknown', 'added': [], 'removed': [],
                'uncertain_transitions': [], 'unknown_groups': names}
    added, removed, uncertain, unknown = [], [], [], []
    for name in names:
        first, last = membership_state(before, name), membership_state(after, name)
        if 'unknown' in (first, last):
            unknown.append(name)
            if first != last:
                uncertain.append({'name': name, 'before': first, 'after': last})
        elif first == 'unassigned' and last == 'assigned':
            added.append(name)
        elif first == 'assigned' and last == 'unassigned':
            removed.append(name)
    complete = 'unknown_groups' in before and 'unknown_groups' in after
    status = 'uncertain' if unknown or not complete else 'changed' if added or removed else 'unchanged'
    return {'status': status, 'added': added, 'removed': removed,
            'uncertain_transitions': uncertain, 'unknown_groups': unknown}


def group_change_summaries(left, right, details, old, new):
    def rules(index):
        if 'policy' not in index:
            return None
        return {rule['name']: {key: value for key, value in rule.items() if key != 'name'}
                for rule in index['policy']['groups']}
    first_rules, last_rules = rules(left), rules(right)
    names = set(first_rules or {}) | set(last_rules or {})
    for row in left['files'] + right['files']:
        names.update(row.get('groups', []))
        names.update(row.get('unknown_groups', []))
    summaries = {}
    for name in sorted(names):
        if first_rules is None or last_rules is None:
            comparison = 'unknown_rule'
        elif name not in first_rules and name not in last_rules:
            comparison = 'unknown_rule'
        elif name not in first_rules:
            comparison = 'rule_added'
        elif name not in last_rules:
            comparison = 'rule_removed'
        elif first_rules[name] != last_rules[name]:
            comparison = 'rule_changed'
        else:
            comparison = 'comparable'
        comparable = comparison == 'comparable'
        empty = 0 if comparable else None
        summaries[name] = {'comparison': comparison, 'comparable': comparable,
                           'rule_changed': comparison == 'rule_changed',
                           'paired_files': empty, 'fingerprint_changes': empty,
                           'known_positive_added_delta': empty,
                           'known_positive_deleted_delta': empty,
                           'known_positive_hunks_delta': empty,
                           'unknown_metric_comparisons': empty,
                           'unknown_membership_pairs': empty}
    for item in details:
        before, after = old[item['path']][0], new[item['path']][0]
        for name, summary in summaries.items():
            if not summary['comparable']:
                continue
            states = membership_state(before, name), membership_state(after, name)
            if 'unknown' in states:
                summary['unknown_membership_pairs'] += 1
                continue
            if 'assigned' not in states:
                continue
            summary['paired_files'] += 1
            summary['fingerprint_changes'] += before['fingerprint'] != after['fingerprint']
            for metric in COMPARE_METRICS:
                value = item[metric + '_delta']
                if value is None:
                    summary['unknown_metric_comparisons'] += 1
                elif value > 0:
                    summary['known_positive_' + metric + '_delta'] += value
    return summaries


def path_assignment_status(rows):
    # The gate is path-level: any known unassigned occurrence makes the path unassigned.
    states = [assignment_status(row) for row in rows]
    if False in states:
        return False
    if all(state is True for state in states):
        return True
    return None


def compare_indexes(left, right):
    index_validate(left)
    index_validate(right)
    ambiguities = []
    old, new = {}, {}
    for row in left['files']:
        old.setdefault(row['path'], []).append(row)
    for row in right['files']:
        new.setdefault(row['path'], []).append(row)
    added, removed, changed, unchanged, ambiguous = [], [], [], [], []
    details = []
    for path in sorted(set(old) | set(new)):
        before, after = old.get(path, []), new.get(path, [])
        if len(before) > 1 or len(after) > 1:
            ambiguous.append(path)
            ambiguities.append({'path': path, 'before_occurrences': [r['file_index'] for r in before],
                                'after_occurrences': [r['file_index'] for r in after]})
            # COMPARE_AMBIGUOUS
            continue
        if not before:
            added.append(path)
            continue
        if not after:
            removed.append(path)
            continue
        a, b = before[0], after[0]
        (changed if a['fingerprint'] != b['fingerprint'] else unchanged).append(path)
        item = {'path': path, 'before_occurrence': a['file_index'], 'after_occurrence': b['file_index']}
        item['groups_change'] = membership_changes(a, b)
        item['kind_change'] = {'status': 'unknown'}
        if 'kind' in a and 'kind' in b:
            item['kind_change'] = {'status': 'changed' if a['kind'] != b['kind'] else 'unchanged',
                                   'before': a['kind'], 'after': b['kind']}
        item['added_delta'] = (b['added'] - a['added']
            if a.get('added') is not None and b.get('added') is not None else None)
        item['deleted_delta'] = (b['deleted'] - a['deleted']
            if a.get('deleted') is not None and b.get('deleted') is not None else None)
        item['hunks_delta'] = (b['hunks'] - a['hunks']
            if a.get('hunks') is not None and b.get('hunks') is not None else None)
        # COMPARE_DETAIL
        details.append(item)
    report = {'schema': 1, 'artifact_kind': 'hunkparcel-index-diff', 'version': __version__,
              'left_source_sha256': left['source_sha256'], 'right_source_sha256': right['source_sha256'],
              'input_kinds': [left.get('input_kind', 'unknown'), right.get('input_kind', 'unknown')],
              'added_paths': added, 'removed_paths': removed, 'fingerprint_changed_paths': changed,
              'fingerprint_unchanged_paths': unchanged, 'ambiguous_paths': ambiguous,
              'details': details, 'human_review': 'not_recorded', 'contains_patch_body': False,
              'identity_basis': 'unique-exact-path-only; duplicate paths are not paired; renames are add/remove',
              'privacy_scope': 'retains filenames and groups; no patch body; hashes do not prove review'}
    report['ambiguities'] = ambiguities
    report['group_changes'] = group_change_summaries(left, right, details, old, new)
    report['group_summary_scope'] = 'same-predicate groups only; unique-path pairs with known memberships; unknown members are counted separately; positive workload is not a behavioral regression'
    newly_unassigned, unknown_assignment = [], []
    for path in sorted(set(new)):
        before, after = old.get(path, []), new[path]
        current = path_assignment_status(after)
        if current is True:
            continue
        previous = path_assignment_status(before) if before else True
        if previous is False:
            continue
        if current is False and previous is True:
            newly_unassigned.append(path)
        else:
            unknown_assignment.append(path)
    report['new_unassigned_paths'] = newly_unassigned
    report['unknown_assignment_paths'] = unknown_assignment
    report['new_unassigned_scope'] = 'paths present after: any known unassigned occurrence; only newly or possibly newly unassigned paths block'
    # COMPARE_REPORT
    return report


def revision_demo():
    policy = {'schema': 1, 'groups': POLICY_DEMO_GROUPS}
    before_text = DEMO_DIFF
    after_text = DEMO_DIFF.replace('new_synthetic', 'changed_synthetic')
    after_text = after_text.replace('docs/old.md', 'docs/new.md')
    right_policy = policy
    right_policy = {'schema': 1, 'groups': [{'name': 'handoff', 'prefix': 'src/'}]}
    after_text = after_text.replace('diff --git a/empty.txt b/empty.txt\nnew file mode 100644', 'diff --git a/empty.txt b/empty.txt\nold mode 100644\nnew mode 100755')
    after_text = after_text.replace('@@ -1,2 +1,2 @@', '@@ -1,2 +1,4 @@', 1)
    after_text = after_text.replace('+changed_synthetic\n', '+changed_synthetic\n+extra_one\n+extra_two\n', 1)
    after_text = after_text.replace('@@ -1,2 +1,4 @@', '@@ -1,3 +1,4 @@', 1)
    after_text = after_text.replace('-old_synthetic\n', '-old_synthetic\n-extra_removed\n', 1)
    after_text = after_text.replace('diff --git a/src/helper.py', '@@ -20 +22 @@\n-old_third\n+new_third\ndiff --git a/src/helper.py', 1)
    helper = before_text[before_text.index('diff --git a/src/helper.py'):before_text.index('diff --git a/docs/old.md')]
    before_text += helper
    right_policy = {'schema': 1, 'groups': [{'name': 'handoff', 'prefix': 'missing/'}]}
    # REVISION_INPUT
    before_files, after_files = parse_diff(before_text), parse_diff(after_text)
    left = build_index(before_files, group_report(before_files, before_text, policy, 'synthetic-demo'))
    right = build_index(after_files, group_report(after_files, after_text, right_policy, 'synthetic-demo'))
    # REVISION_DEMO
    return left, right


def save_new_document(path, document):
    # Encode every nested string before creating any filesystem entry.
    payload = (json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')
    # Publish complete bytes on the same filesystem without replacing a destination.
    # Windows rename is exclusive; POSIX uses a hard link because rename can replace.
    folder = tempfile.TemporaryDirectory(prefix='.hunkparcel-save-', dir=path.parent,
                                         ignore_cleanup_errors=True)
    try:
        temporary = Path(folder.name) / 'index.json'
        temporary.write_bytes(payload)
        if os.name == 'nt':
            os.rename(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        try:
            folder.cleanup()
        except OSError:
            # Cleanup cannot reverse publication or replace a write/publication error.
            pass


COMPARE_METRICS.append('added')

COMPARE_METRICS.append('deleted')

COMPARE_METRICS.append('hunks')

def assignment_status(row):
    if 'groups' not in row:
        return None
    if row['groups']:
        return True
    if 'unknown_groups' not in row or row['unknown_groups']:
        return None
    return False

def index_markdown(report):
    def label(value):
        # Entities are decoded after Markdown syntax parsing, including inside raw <code>.
        # Encoding every character prevents links, emphasis, autolinks and table splitting.
        return '<code>' + ''.join('&#' + str(ord(char)) + ';' for char in str(value)) + '</code>'
    def number(value):
        return 'unknown' if value is None else str(value)
    kinds = [value if value in ('synthetic-demo', 'user-diff') else 'unknown'
             for value in report['input_kinds']]
    lines = ['# HunkParcel revision handoff', '',
             'Input kinds (before, after): ' + ', '.join(label(value) for value in kinds),
             'Human review: not_recorded. Fingerprints and counts do not prove execution or review.',
             'Paths and group labels remain visible; patch bodies are omitted.', '']
    for key in ['added_paths', 'removed_paths', 'fingerprint_changed_paths', 'ambiguous_paths',
                'new_unassigned_paths', 'unknown_assignment_paths']:
        lines.extend(['## ' + key, ''])
        lines.extend('- ' + label(path) for path in report[key])
        if not report[key]:
            lines.append('(none)')
        lines.append('')
    lines.extend(['## Paired metrics', '', '| Path | Added delta | Deleted delta | Hunk delta |', '| --- | --- | --- | --- |'])
    for item in report['details']:
        values = [number(item[key]) for key in ['added_delta', 'deleted_delta', 'hunks_delta']]
        lines.append('| ' + label(item['path']) + ' | ' + ' | '.join(values) + ' |')
    lines.extend(['', '## Group comparison', '',
                  '| Group | Rule comparison | Paired files | Fingerprint changes |',
                  '| --- | --- | --- | --- |'])
    for name, summary in sorted(report['group_changes'].items()):
        lines.append('| ' + label(name) + ' | ' + summary['comparison'] + ' | ' +
                     number(summary['paired_files']) + ' | ' + number(summary['fingerprint_changes']) + ' |')
    lines.extend(['', '## Group membership transitions', '',
                  '| Path | Group | Before | After | Certainty |', '| --- | --- | --- | --- | --- |'])
    for item in report['details']:
        change = item['groups_change']
        transitions = [(name, 'unassigned', 'assigned', 'known') for name in change['added']]
        transitions += [(name, 'assigned', 'unassigned', 'known') for name in change['removed']]
        transitions += [(row['name'], row['before'], row['after'], 'uncertain')
                        for row in change['uncertain_transitions']]
        for name, before, after, certainty in transitions:
            lines.append('| ' + label(item['path']) + ' | ' + label(name) + ' | ' + before + ' | ' + after + ' | ' + certainty + ' |')
    if 'new_unassigned_gate' in report:
        lines.extend(['', 'New-unassigned gate passed: ' + str(report['new_unassigned_gate']['passed']).lower()])
    return '\n'.join(lines) + '\n'

# REVISION_HELPERS

# MAJOR_HELPERS

# HELPERS



WORKBENCH_TEMPLATE = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src \'none\'; connect-src \'none\'; form-action \'none\'; base-uri \'none\'"><title>HunkParcel 离线工作台</title><style>body{margin:0;background:#f5f5ef;color:#172b2b;font:16px/1.5 system-ui}main{max-width:1280px;margin:auto;padding:30px}header{border-bottom:3px solid #22756a;margin-bottom:20px}h1{font-size:32px;margin:0}h2{font-size:20px}small,.muted{color:#526766}button,input,select,textarea{font:inherit;padding:8px;border:1px solid #809a94;border-radius:4px}button{background:white;color:#164c45;cursor:pointer}button:hover,button[aria-pressed=true]{background:#d8ebe3}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #b26926}button:disabled{opacity:.45;cursor:default}label{display:inline-flex;gap:8px;align-items:center;margin:4px 12px 4px 0}.tools{padding:12px;background:#e7eee8;margin:12px 0;display:flex;gap:8px;flex-wrap:wrap;align-items:center}.layout{display:grid;grid-template-columns:minmax(320px,1fr) minmax(280px,.8fr);gap:18px}.panel{background:white;border:1px solid #c8d6ce;border-radius:6px;padding:16px}#rows{display:grid;gap:7px}.row{text-align:left;width:100%;display:flex;justify-content:space-between;gap:15px;overflow-wrap:anywhere}.row.active{border:2px solid #196251;background:#e3f0e7}.badge{white-space:nowrap}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f5f0;padding:10px}textarea{box-sizing:border-box;width:100%;min-height:95px}#summary{font-weight:600}#printView{border:2px solid #22756a;padding:20px;margin-top:20px}table{border-collapse:collapse;width:100%}th,td{padding:8px;text-align:left;border-bottom:1px solid #ddd;overflow-wrap:anywhere}a{color:#165c55}#feedback{min-height:24px}@media(max-width:760px){main{padding:16px}.layout{grid-template-columns:1fr}}@media print{main > :not(#printView), #printView button{display:none!important}#printView{border:0;margin:0}body{background:white}}</style><main><header><p>本地运行 · 离线 · v3.49.0</p><h1>HunkParcel 离线工作台</h1><p>浏览已观察到的证据，整理需要交接的条目。</p></header><p id="origin"></p><p class="muted">人工审阅：not_recorded。生成、选择和导出均不能证明已执行或已人工审阅。</p><details><summary>使用自己的本地文件</summary><pre id="command"></pre><p>直接打开生成的 HTML，无需网络或服务器。名称和路径仍然可见；若标识敏感，请保存在本地。</p></details><div class="tools" id="controls"></div><div id="breadcrumbs" class="tools"></div><div id="groups"></div><p id="summary" role="status" aria-live="polite"></p><p id="unknown"></p><div id="keyboard"></div><div class="layout"><section class="panel"><h2>已观察条目</h2><div id="rows"></div></section><section class="panel" id="detail"></section></div><p id="feedback" role="status" aria-live="polite"></p><section id="draft" class="panel"></section><section id="comparison" class="panel"></section><section id="provenance"></section><article id="printView" hidden></article><details id="coordinateWorkbench"><summary>行坐标工作台</summary><div id="coordinateControls"></div><div id="coordinateRows"></div><div id="coordinateTools"></div><div id="coordinateResult" role="status"></div></details>\n</main><script id="dataset" type="application/json">DATASET</script><script>\nconst data=JSON.parse(document.getElementById(\'dataset\').textContent);\nconst $=id=>document.getElementById(id);\nconst rows=data.rows;\nconst inputKinds = {\'user-diff\':\'用户提供的补丁\',\'user-samples\':\'用户提供的样本\',\'synthetic-demo\':\'内置合成示例\',\'saved-baseline\':\'已保存的基线\'};\nconst sourceTitle = data.input_kind === \'synthetic-demo\' ? \'内置合成示例\' : data.source;\nconst kindTitle = inputKinds[data.input_kind] || \'未知输入类别\';\n$(\'origin\').textContent = \'来源：\' + sourceTitle + \' · 输入类别：\' + kindTitle;\n$(\'command\').textContent=data.command;\nconst state={query:\'\',category:\'\',sort:\'source\',directory:\'\',threshold:0,metadata:false,selected:new Set(),candidates:false,active:null,hunk:0,extension:\'\',notes:{},type:\'\',multitype:false,missing:false,depth:\'\',ancestor:\'$\',leaves:false,min:0};\nconst filters=[];\nconst categoryLabels={add:\'新增\',delete:\'移除\',modify:\'修改\',binary:\'二进制\',mode:\'模式元数据\',rename:\'重命名\',copy:\'复制\',unknown:\'未知\'};\nconst typeLabels={null:\'null（显式空值）\',object:\'object（对象）\',array:\'array（数组）\',string:\'string（字符串）\',number:\'number（数字）\',boolean:\'boolean（布尔）\'};\nconst afterRender=[];\nconst details=[];\nconst controls=$(\'controls\');\nfunction elem(tag,text,parent){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(parent)parent.appendChild(e);return e;}\nfunction button(label,callback,parent=controls){const b=elem(\'button\',label,parent);b.type=\'button\';b.onclick=callback;return b;}\nfunction choice(label,options,callback){const l=elem(\'label\',label,controls),s=elem(\'select\',undefined,l);for(const [value,title] of options){const o=elem(\'option\',title,s);o.value=value;}s.onchange=()=>{callback(s.value);render();};return s;}\nfunction toggle(label,key){const l=elem(\'label\',undefined,controls),c=elem(\'input\',undefined,l);c.type=\'checkbox\';elem(\'span\',label,l);c.onchange=()=>{state[key]=c.checked;render();};return c;}\nfunction number(label, callback) {\n    const field = elem(\'label\', label, controls);\n    const input = elem(\'input\', undefined, field);\n    input.type = \'number\';\n    input.min = \'0\';\n    input.step = \'1\';\n    input.value = \'0\';\n    const validationMessage = \'请输入非负整数\';\n    input.oninput = () => {\n        const feedback = $(\'feedback\');\n        input.setCustomValidity(\'\');\n        const value = Number(input.value);\n        if (!input.validity.valid || !Number.isSafeInteger(value) || value < 0) {\n            input.setCustomValidity(validationMessage);\n            feedback.textContent = validationMessage;\n            return;\n        }\n        if (feedback.textContent === validationMessage) feedback.textContent = \'\';\n        callback(value);\n        render();\n    };\n    return input;\n}\nfunction show(value){return value===null||value===undefined?\'未知／不适用\':String(value);}\nfunction active(){return rows.find(r=>r.id===state.active);}\nfunction matches(){let found=rows.filter(r=>filters.every(fn=>fn(r)));const key=state.sort;if(key!==\'source\')found.sort((a,b)=>{const x=a[key],y=b[key];if(x===null||x===undefined)return y===null||y===undefined?a.order-b.order:1;if(y===null||y===undefined)return -1;return y-x||a.order-b.order;});return found;}\nfunction selectRow(row){state.active=row.id;state.hunk=0;render();}\nfunction renderDetail(){const box=$(\'detail\');box.replaceChildren();const row=active();if(!row){elem(\'p\',\'选择一项，查看已观察到的证据。\',box);return;}elem(\'h2\',row.path,box);elem(\'p\',\'出现项／字段标识：\'+row.id,box);for(const fn of details)fn(row,box);}\nfunction render(){const found=matches();$(\'summary\').textContent=found.length+\' 项匹配 / 共 \'+rows.length+\' 项 · \'+state.selected.size+\' 项已选\';$(\'rows\').replaceChildren();if(!found.length)elem(\'p\',rows.length?\'没有匹配项。请清除筛选或扩大范围。\':\'输入中没有已观察字段。请提供非空的 JSON/JSONL 样本。\',$(\'rows\'));for(const row of found){const b=button(row.path,()=>selectRow(row),$(\'rows\'));b.className=\'row\'+(row.id===state.active?\' active\':\'\');b.dataset.rowId=String(row.id);b.setAttribute(\'aria-pressed\',String(row.id===state.active));elem(\'span\',row.caption,b);}renderDetail();for(const fn of afterRender)fn(found);}\nfunction download(name,text,type=\'text/plain\'){const u=URL.createObjectURL(new Blob([text],{type}));const a=elem(\'a\');a.href=u;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);$(\'feedback\').textContent=\'已下载：\'+name;}\nfunction picked(){return rows.filter(r=>state.selected.has(r.id));}\nfunction escaped(value){return \'<code>\'+Array.from(String(value)).map(c=>\'&#\'+c.codePointAt(0)+\';\').join(\'\')+\'</code>\';}\nfunction selectionControls(row,box){const b=button(state.selected.has(row.id)?\'从交接清单移除\':\'加入交接清单\',()=>{if(state.selected.has(row.id))state.selected.delete(row.id);else state.selected.add(row.id);render();},box);b.setAttribute(\'aria-pressed\',String(state.selected.has(row.id)));}\nfunction table(parent,columns,items){const t=elem(\'table\',undefined,parent),head=elem(\'tr\',undefined,elem(\'thead\',undefined,t));for(const column of columns)elem(\'th\',column,head);const body=elem(\'tbody\',undefined,t);for(const item of items){const tr=elem(\'tr\',undefined,body);for(const v of item)elem(\'td\',show(v),tr);}return t;}\nfunction printSummary(title, items) {\n    const box = $(\'printView\');\n    box.hidden = false;\n    box.replaceChildren();\n    elem(\'h2\', title, box);\n    elem(\'p\', \'来源：\' + sourceTitle + \' · 输入类别：\' + kindTitle + \' · 版本：\' + data.version, box);\n    elem(\'h3\', \'筛选范围\', box);\n    const range = [[\'搜索路径\', state.query || \'全部\'], [\'文件类别\', categoryLabels[state.category] || \'全部\'],\n        [\'目录\', state.directory === \'(root)\' ? \'根目录\' : state.directory || \'全部\'], [\'扩展名\', state.extension === \'(no extension)\' ? \'无扩展名\' : state.extension || \'全部\'],\n        [\'改动行数严格大于\', large.checked ? state.threshold : \'未启用\'], [\'仅看无文本 hunk／元数据\', state.metadata ? \'是\' : \'否\'],\n        [\'仅看交接候选\', state.candidates ? \'是\' : \'否\'], [\'排序\', sorting.selectedOptions[0].textContent]];\n    table(box, [\'筛选项\', \'当前设置\'], range);\n    elem(\'p\', \'当前匹配 \' + matches().length + \' 项，本摘要列出 \' + items.length + \' 项。\', box);\n    elem(\'p\', \'人工审阅：not_recorded。生成、选择和导出均不能证明已执行或已人工审阅。\', box);\n    table(box, [\'出现项\',\'路径\',\'新增行\',\'删除行\',\'hunk 数\',\'备注\'], items.map(r => [r.occurrence,r.path,r.added,r.deleted,r.hunks,r.note]));\n    button(\'打印已生成摘要\', () => window.print(), box);\n}\n// feature-10\ndetails.push((r,b)=>{elem(\'p\',\'新增行：\'+show(r.added)+\' · 删除行：\'+show(r.deleted)+\' · hunk 数：\'+r.hunks.length,b);});\n// feature-11\nconst search=elem(\'label\',\'按路径搜索\',controls),q=elem(\'input\',undefined,search);q.type=\'search\';q.oninput=()=>{state.query=q.value;render();};button(\'清除搜索\',()=>{q.value=\'\';state.query=\'\';render();});filters.push(r=>r.path.toLowerCase().includes(state.query.toLowerCase()));\n// feature-12\ndetails.push((r,b)=>{elem(\'h3\',\'hunk 位置与大小\',b);for(const h of r.hunks)elem(\'p\',\'hunk \'+h.hunk_index+\' · 旧侧 \'+h.old_range.join(\',\')+\' · 新侧 \'+h.new_range.join(\',\')+\' · 改动行 \'+h.changed,b);if(!r.hunks.length)elem(\'p\',\'没有观察到文本 hunk。\',b);});\n// feature-13\nchoice(\'文件类别\',[[\'\',\'全部类别\'],...Array.from(new Set(rows.map(r=>r.category))).sort().map(v=>[v,categoryLabels[v]||v])],v=>state.category=v);filters.push(r=>!state.category||r.category===state.category);\n// feature-14\nconst sorting=choice(\'文件排序\',[[\'source\',\'源文件顺序\'],[\'changed\',\'改动行数从多到少\']],v=>state.sort=v);\n// feature-15\nconst dirs=elem(\'section\',undefined,$(\'groups\'));elem(\'h2\',\'目录工作量\',dirs);for(const name of Array.from(new Set(rows.map(r=>r.directory))).sort()){const items=rows.filter(r=>r.directory===name);const known=items.filter(r=>r.changed!==null);button((name===\'(root)\'?\'根目录\':name)+\' · \'+items.length+\' 个文件 · \'+known.reduce((n,r)=>n+r.changed,0)+\' 行已知改动 · \'+(items.length-known.length)+\' 项未知\',()=>{state.directory=name;render();},dirs);}button(\'全部目录\',()=>{state.directory=\'\';render();},dirs);filters.push(r=>!state.directory||r.directory===state.directory);\n// feature-16\nconst large=toggle(\'仅看较大改动\',\'large\');number(\'改动行数严格大于\',v=>state.threshold=v);filters.push(r=>!large.checked||r.changed!==null&&r.changed>state.threshold);\n// feature-17\ntoggle(\'仅看无文本 hunk／元数据\',\'metadata\');filters.push(r=>!state.metadata||!r.hunks.length);details.push((r,b)=>{if(!r.hunks.length){elem(\'p\',\'没有文本 hunk：\'+r.reason,b);elem(\'pre\',r.metadata.join(\'\\n\')||\'没有额外的已观察元数据\',b);}});\n// feature-18\ndetails.push(selectionControls);\n// feature-19\ntoggle(\'仅看交接候选\',\'candidates\');filters.push(r=>!state.candidates||state.selected.has(r.id));\n// feature-20\nbutton(\'下载已选路径清单\',()=>download(\'hunkparcel-paths.txt\',\'来源：\'+sourceTitle+\'\\n人工审阅：not_recorded\\n\'+picked().map(r=>\'出现项 \'+r.id+\'\\t\'+r.path).join(\'\\n\')+\'\\n\'));\n// feature-21\ndetails.push((r,b)=>{elem(\'h3\',\'hunk 导航\',b);const prev=button(\'上一个 hunk\',()=>{state.hunk--;renderDetail();},b);prev.disabled=state.hunk<=0;const next=button(\'下一个 hunk\',()=>{state.hunk++;renderDetail();},b);next.disabled=state.hunk>=r.hunks.length-1;const h=r.hunks[state.hunk];elem(\'p\',h?\'当前 hunk \'+h.hunk_index+\' / \'+r.hunks.length+\' · 改动行 \'+h.changed:\'没有可用的文本 hunk\',b);});\n// feature-22\ndetails.push((r,b)=>{const h=r.hunks[state.hunk];elem(\'p\',h?\'原补丁物理行：\'+h.physical[0]+\'–\'+h.physical[1]+\'（从 1 开始，包含首尾、hunk 头和 EOF 标记）\':\'没有可定位的文本 hunk 物理行\',b);});\n// feature-23\nchoice(\'扩展名\',[[\'\',\'全部扩展名\'],...Array.from(new Set(rows.map(r=>r.extension))).sort().map(v=>[v,v===\'(no extension)\'?\'无扩展名\':v])],v=>state.extension=v);filters.push(r=>!state.extension||r.extension===state.extension);\n// feature-24\nfor(const [value,label] of [[\'added\',\'新增行数从多到少\'],[\'deleted\',\'删除行数从多到少\']]){const o=elem(\'option\',label,sorting);o.value=value;}\n// feature-25\n$(\'rows\').addEventListener(\'keydown\',event=>{if(![\'ArrowDown\',\'ArrowUp\',\'Home\',\'End\'].includes(event.key))return;const found=matches();if(!found.length)return;event.preventDefault();let index=found.findIndex(r=>r.id===state.active);index=event.key===\'Home\'?0:event.key===\'End\'?found.length-1:Math.max(0,Math.min(found.length-1,index+(event.key===\'ArrowDown\'?1:-1)));selectRow(found[index]);const target=Array.from($(\'rows\').children).find(b=>b.dataset.rowId===String(state.active));if(target)target.focus();});elem(\'p\',\'键盘操作：先聚焦文件，再用上下方向键、Home 或 End 移动。\',$(\'keyboard\'));\n// feature-26\ndetails.push((r,b)=>{const l=elem(\'label\',\'本次会话交接备注\',b),n=elem(\'textarea\',undefined,l);n.value=state.notes[r.id]||\'\';n.oninput=()=>{state.notes[r.id]=n.value;};button(\'清除备注\',()=>{delete state.notes[r.id];renderDetail();},b);elem(\'p\',\'备注只保留在本页会话中，不会把任何 hunk 标记为已审阅。\',b);});\n// feature-27\nbutton(\'下载 Markdown 交接清单\',()=>{const text=[\'# HunkParcel 交接清单\',\'\',\'来源：\'+escaped(sourceTitle),\'人工审阅：not_recorded\',\'\'];for(const r of picked())text.push(\'- 出现项 \'+r.id+\': \'+escaped(r.path)+\'；备注：\'+escaped(state.notes[r.id]||\'\'));download(\'hunkparcel-handoff.md\',text.join(\'\\n\')+\'\\n\',\'text/markdown\');});\n// feature-28\nbutton(\'对照两个已选文件\',()=>{const items=picked();const box=$(\'comparison\');box.replaceChildren();if(items.length!==2){elem(\'p\',\'请恰好选择两个文件出现项进行对照。\',box);return;}elem(\'h2\',\'已选文件工作量对照\',box);table(box,[\'出现项\',\'路径\',\'新增行\',\'删除行\',\'hunk 数\'],items.map(r=>[r.id,r.path,r.added,r.deleted,r.hunks.length]));});\n// feature-29\nbutton(\'生成已选项摘要\',()=>printSummary(\'已选补丁工作量\',picked().map(r=>({occurrence:r.id,path:r.path,added:r.added,deleted:r.deleted,hunks:r.hunks.length,note:state.notes[r.id]||\'\'}))));\n{\nconst panel = $(\'coordinateWorkbench\'), coordinateControls = $(\'coordinateControls\');\nconst tools = $(\'coordinateTools\'), display = $(\'coordinateResult\'), grid = $(\'coordinateRows\');\nconst kinds = {context:\'上下文\', delete:\'删除\', add:\'新增\', eof:\'无末尾换行标记\'};\nfunction selectInput(label, parent, options) {\n    const input = elem(\'select\', undefined, elem(\'label\', label, parent));\n    for (const [value, name] of options) elem(\'option\', name, input).value = value;\n    return input;\n}\nfunction entryOptions() { return rows.map(row => [String(row.id), `出现项 ${row.id} · ${row.path}`]); }\nconst entryChoice = selectInput(\'坐标文件出现项\', coordinateControls, entryOptions());\nconst hunkChoice = selectInput(\'坐标 hunk\', coordinateControls, []);\nfunction field(label, parent=tools) {\n    return elem(\'input\', undefined, elem(\'label\', label, parent));\n}\nfunction currentEntry() { return rows.find(row => String(row.id) === entryChoice.value); }\nfunction currentHunk() { return currentEntry()?.hunks.find(h => String(h.hunk_index) === hunkChoice.value); }\nfunction positionRows(hunk=currentHunk()) { return hunk?.coordinates ?? []; }\nfunction pair(row) { return [row.old ?? \'空\', row.new ?? \'空\']; }\nfunction pointRow(row) { return [row.physical, ...pair(row), kinds[row.kind]]; }\nfunction positions(box, items) {\n    table(box, [\'补丁物理行\', \'旧侧行\', \'新侧行\', \'种类\'], items.map(pointRow));\n}\nfunction showGrid() {\n    grid.replaceChildren();\n    const bodyRows = positionRows().filter(row => row.kind !== \'eof\');\n    if (bodyRows.length) positions(grid, bodyRows);\n    else elem(\'p\', \'此出现项没有文本 hunk 坐标。\', grid);\n}\nfunction loadHunks() {\n    hunkChoice.replaceChildren();\n    for (const h of currentEntry()?.hunks ?? []) elem(\'option\', `hunk ${h.hunk_index}`, hunkChoice).value = String(h.hunk_index);\n    hunkChoice.disabled = !hunkChoice.options.length;\n    showGrid();\n}\nfunction clearOutput() { display.replaceChildren(); }\nfunction message(text) { elem(\'p\', text, display); }\nfunction lineNumber(value) { return /^[1-9][0-9]*$/.test(value) ? value : null; }\nfunction allHunks() { return rows.flatMap(entry => entry.hunks.map(hunk => ({entry, hunk}))); }\nfunction points(hunks) {\n    return hunks.flatMap(({entry,hunk}) => positionRows(hunk).map(row => ({entry,hunk,row})));\n}\nfunction selectPoint({entry,hunk,row}) {\n    entryChoice.value = String(entry.id);\n    loadHunks();\n    hunkChoice.value = String(hunk.hunk_index);\n    showGrid();\n    if (row) focusPhysical(row);\n}\nfunction pointText({entry,hunk,row}) {\n    return `出现项 ${entry.id} · ${entry.path} · hunk ${hunk.hunk_index} · 补丁第 ${row.physical} 行`;\n}\nfunction pointResult(point) {\n    selectPoint(point);\n    message(pointText(point));\n    positions(display, [point.row]);\n}\nentryChoice.onchange = () => { loadHunks(); clearOutput(); };\nhunkChoice.onchange = () => { showGrid(); clearOutput(); };\nloadHunks();\nfunction sideSearch(side, title) {\n    const group = elem(\'div\', undefined, tools);\n    const input = field(`${title}行号`, group);\n    input.inputMode = \'numeric\';\n    button(`查找${title}行`, () => {\n        clearOutput();\n        const value = lineNumber(input.value);\n        if (!value) return message(\'请输入从 1 开始的十进制行号。\');\n        const entry = currentEntry();\n        const hit = points(entry.hunks.map(hunk => ({entry,hunk}))).find(item => item.row[side] === value);\n        if (hit) pointResult(hit);\n        else message(`当前文件出现项的${title}第 ${value} 行未出现在补丁正文中。`);\n    }, group);\n}\nsideSearch(\'old\', \'旧侧\');\nsideSearch(\'new\', \'新侧\');\nfunction physicalPoint(value) {\n    const number = lineNumber(value);\n    if (!number) return {reason:\'请输入从 1 开始的十进制行号。\'};\n    if (BigInt(number) > BigInt(data.patch_lines)) return {reason:`补丁共有 ${data.patch_lines} 个物理行；第 ${number} 行超出范围。`};\n    const physical = Number(number);\n    const binaryKinds = {header:\'二进制补丁头\',payload:\'二进制载荷\',separator:\'二进制块分隔行\'};\n    for (const entry of rows) {\n        const region = (entry.binary_regions ?? []).find(([first,last]) => first <= physical && physical <= last);\n        if (region) return {reason:`第 ${number} 行是出现项 ${entry.id} 的${binaryKinds[region[2]]}。旧侧和新侧行坐标为空。`};\n    }\n    const hit = allHunks().find(({hunk}) => hunk.physical[0] <= Number(number) && Number(number) <= hunk.physical[1]);\n    if (!hit) return {reason:`第 ${number} 行属于补丁头部或元数据。`};\n    const row = positionRows(hit.hunk).find(item => item.physical === Number(number));\n    if (!row) return {reason:`第 ${number} 行是出现项 ${hit.entry.id} 的 hunk ${hit.hunk.hunk_index} 头部。`, hit};\n    return {...hit,row};\n}\nconst physicalGroup = elem(\'div\', undefined, tools);\nconst physicalInput = field(\'补丁物理行号\', physicalGroup);\nphysicalInput.inputMode = \'numeric\';\nbutton(\'定位补丁物理行\', () => {\n    clearOutput();\n    const found = physicalPoint(physicalInput.value);\n    if (found.row) pointResult(found);\n    else { if (found.hit) selectPoint(found.hit); message(found.reason); }\n}, physicalGroup);\nbutton(\'查对侧坐标\', () => {\n    clearOutput();\n    const found = physicalPoint(physicalInput.value);\n    if (!found.row) return message(found.reason);\n    pointResult(found);\n    const {kind,old,new:next} = found.row;\n    message(kind === \'context\' ? `上下文对应：旧侧 ${old} ⇔ 新侧 ${next}` :\n        kind === \'delete\' ? \'新侧没有对应行。\' : kind === \'add\' ? \'旧侧没有对应行。\' : \'标记没有独立文件行坐标。\');\n}, physicalGroup);\nfunction gapText(start, end) { return start === end ? String(start) : `${start}–${end}`; }\nfunction intervalSearch(side,title) {\n    const group = elem(\'div\', undefined, tools);\n    const startInput = field(`${title}区间起点`, group), endInput = field(`${title}区间终点`, group);\n    button(`查询${title}区间`, () => {\n        clearOutput();\n        const first = lineNumber(startInput.value), last = lineNumber(endInput.value);\n        if (!first || !last || BigInt(first) > BigInt(last)) return message(\'请输入有效的闭区间，起点不大于终点。\');\n        const entry = currentEntry(), end = BigInt(last);\n        const relevant = points(entry.hunks.map(hunk => ({entry,hunk}))).filter(item => {\n            const value = item.row[side];\n            return value !== null && BigInt(value) >= BigInt(first) && BigInt(value) <= end;\n        });\n        let edge = BigInt(first);\n        const gaps = [];\n        for (const item of relevant) {\n            const value = BigInt(item.row[side]);\n            if (value > edge) gaps.push(gapText(edge, value - 1n));\n            edge = value + 1n;\n        }\n        if (edge <= end) gaps.push(gapText(edge, end));\n        message(`出现项 ${entry.id} · ${title}区间 ${first}–${last} · ${relevant.length} 条已观察正文行`);\n        table(display, [\'hunk\', \'补丁物理行\', \'旧侧行\', \'新侧行\', \'种类\'], relevant.map(item => [item.hunk.hunk_index,...pointRow(item.row)]));\n        message(\'未出现在补丁的区间：\' + (gaps.join(\'、\') || \'无\'));\n    }, group);\n}\nintervalSearch(\'old\',\'旧侧\');\nintervalSearch(\'new\',\'新侧\');\nfunction blocks(entry, hunk) {\n    const result = [];\n    let chunk = null;\n    const content = positionRows(hunk);\n    for (const [index,row] of content.entries()) {\n        if (row.kind === \'context\') { chunk = null; continue; }\n        if (row.kind === \'eof\') continue;\n        if (!chunk) { chunk = {entry,hunk,number:result.length+1,start:index,end:index,items:[]}; result.push(chunk); }\n        chunk.end = index;\n        chunk.items.push(row);\n    }\n    return result;\n}\nfunction sidesOf(items, axis) {\n    const values = items.map(row => row[axis]).filter(value => value !== null);\n    return values.length ? gapText(values[0], values.at(-1)) : \'空\';\n}\nfunction blockRows(items) {\n    table(display, [\'改动块\',\'补丁物理行\',\'旧侧行\',\'新侧行\'], items.map(({items,number}) => [\n        number,gapText(items[0].physical,items.at(-1).physical),sidesOf(items,\'old\'),sidesOf(items,\'new\')]));\n}\nfunction currentBlocks() { return blocks(currentEntry(),currentHunk()); }\nbutton(\'查看连续改动块\', () => {\n    clearOutput();\n    const items = currentBlocks();\n    if (items.length) blockRows(items); else message(\'当前 hunk 没有可定位的改动块。\');\n}, tools);\nconst blockGroup = elem(\'div\', undefined, tools);\nconst blockNumber = field(\'改动块序号\', blockGroup);\nbutton(\'定位改动块的上下文\', () => {\n    clearOutput();\n    const number = lineNumber(blockNumber.value);\n    const item = number && currentBlocks()[Number(number) - 1];\n    if (!item) return message(\'当前 hunk 中没有该序号的改动块。\');\n    const available = positionRows(item.hunk);\n    const before = available.slice(0,item.start).findLast(row => row.kind === \'context\');\n    const after = available.slice(item.end + 1).find(row => row.kind === \'context\');\n    table(display, [\'锚点\', \'补丁物理行\', \'旧侧行\', \'新侧行\'], [\n        [\'前\',...(before ? [before.physical,...pair(before)] : [\'未观察到\',\'空\',\'空\'])],\n        [\'后\',...(after ? [after.physical,...pair(after)] : [\'未观察到\',\'空\',\'空\'])]]);\n}, blockGroup);\nbutton(\'检查末行换行标记\', () => {\n    clearOutput();\n    const content = positionRows();\n    const markers = content.flatMap((row,i) => {\n        if (row.kind !== \'eof\') return [];\n        const owner = content[i-1];\n        const side = {context:\'旧侧和新侧\',delete:\'旧侧\',add:\'新侧\'}[owner.kind];\n        return [[row.physical,side,owner.physical,...pair(owner)]];\n    });\n    if (markers.length) table(display, [\'标记物理行\',\'归属\',\'正文物理行\',\'旧侧行\',\'新侧行\'], markers);\n    else message(\'当前 hunk 未观察到无末尾换行标记。\');\n}, tools);\nconst blockNavigation = elem(\'div\', undefined, tools);\nlet blockCursor = null;\nentryChoice.addEventListener(\'change\', () => { blockCursor = null; });\nhunkChoice.addEventListener(\'change\', () => { blockCursor = null; });\nfunction navigateBlocks(direction) {\n    clearOutput();\n    const list = allHunks().flatMap(({entry,hunk}) => blocks(entry,hunk));\n    const here = currentHunk(), occurrence = currentEntry().id;\n    const currentIndex = list.findIndex(item => item.items[0].physical === blockCursor && item.hunk === here);\n    const index = currentIndex >= 0 ? currentIndex + direction : direction > 0\n        ? list.findIndex(item => item.entry.id > occurrence || item.entry.id === occurrence && (!here || item.hunk.hunk_index >= here.hunk_index))\n        : list.findLastIndex(item => item.entry.id < occurrence || item.entry.id === occurrence && (!here || item.hunk.hunk_index <= here.hunk_index));\n    const found = list[index];\n    if (!found) return message(direction > 0 ? \'已到最后一个可定位的改动块。\' : \'已到第一个可定位的改动块。\');\n    const point = {entry:found.entry,hunk:found.hunk,row:found.items[0]};\n    blockCursor = point.row.physical;\n    selectPoint(point);\n    message(pointText(point));\n    blockRows([found]);\n}\nbutton(\'上一个改动块\', () => navigateBlocks(-1), blockNavigation);\nbutton(\'下一个改动块\', () => navigateBlocks(1), blockNavigation);\nconst coverageControls = elem(\'div\', undefined, tools);\nconst coverageSide = selectInput(\'区间侧别\', coverageControls, [[\'old\',\'旧侧\'],[\'new\',\'新侧\']]);\nbutton(\'列出可定位区间\', () => {\n    clearOutput();\n    const entry = currentEntry(), side = coverageSide.value;\n    const ranges = entry.hunks.flatMap(hunk => {\n        const values = positionRows(hunk).filter(row => row[side] !== null);\n        if (!values.length) return [];\n        return [[hunk.hunk_index,sidesOf(values,side),values.length]];\n    });\n    message(`出现项 ${entry.id} · ${coverageSide.selectedOptions[0].textContent}`);\n    if (ranges.length) table(display, [\'hunk\',\'可定位行区间\',\'已观察行数\'], ranges);\n    else message(\'该侧没有可定位的正文行。\');\n}, coverageControls);\nconst anchorSchema = \'hunkparcel.anchor/1\';\nfunction anchorOf({entry,hunk,row}) {\n    return {schema:anchorSchema, source_sha256:data.source_sha256, occurrence:entry.id,\n        hunk:hunk.hunk_index, physical:row.physical, old:row.old, new:row.new, kind:row.kind};\n}\nfunction downloadJSON(filename, value) {\n    download(filename, JSON.stringify(value,null,2) + \'\\n\', \'application/json\');\n}\nbutton(\'下载位置锚点 JSON\', () => {\n    clearOutput();\n    const found = physicalPoint(physicalInput.value);\n    if (!found.row) return message(found.reason);\n    pointResult(found);\n    downloadJSON(\'hunkparcel-anchor.json\',anchorOf(found));\n}, physicalGroup);\nconst importGroup = elem(\'div\', undefined, tools);\nconst anchorEditor = elem(\'textarea\', undefined, elem(\'label\',\'锚点 JSON\',importGroup));\nfunction loadTextFile(label, editor, parent) {\n    const input = field(label,parent);\n    input.type = \'file\';\n    input.accept = \'application/json,.json\';\n    let selection = 0;\n    input.onchange = async () => {\n        const revision = ++selection, file = input.files[0];\n        if (!file) return;\n        try { const content = await file.text(); if (revision === selection) editor.value = content; }\n        catch { if (revision === selection) { clearOutput(); message(\'无法读取所选本地文件。\'); } }\n        finally { if (revision === selection) input.value = \'\'; }\n    };\n}\nloadTextFile(\'打开锚点文件\', anchorEditor, importGroup);\nfunction resolveAnchor(value) {\n    if (!value || typeof value !== \'object\' || Array.isArray(value) || value.schema !== anchorSchema)\n        return {reason:\'位置锚点格式不正确。\'};\n    if (value.source_sha256 !== data.source_sha256) return {reason:\'补丁指纹不匹配。\'};\n    if (!Number.isSafeInteger(value.physical) || value.physical <= 0) return {reason:\'补丁物理行不正确。\'};\n    const point = physicalPoint(String(value.physical));\n    if (!point.row) return {reason:point.reason};\n    const expected = anchorOf(point);\n    for (const key of Object.keys(expected)) if (value[key] !== expected[key]) return {reason:\'出现项、hunk、坐标或种类与补丁不符。\'};\n    return point;\n}\nfunction importJSON(editor, apply) {\n    clearOutput();\n    let value;\n    try { value = JSON.parse(editor.value); }\n    catch { return message(\'请输入有效的 JSON 文件内容。\'); }\n    apply(value);\n}\nbutton(\'导入位置锚点\', () => importJSON(anchorEditor, value => {\n    const found = resolveAnchor(value);\n    if (!found.row) return message(found.reason);\n    pointResult(found);\n}), importGroup);\nfunction resolveBatch(value) {\n    if (!Array.isArray(value)) return null;\n    return value.map(resolveAnchor);\n}\nfunction lineage(point) { return point.row ? pointText(point) : point.reason; }\nbutton(\'批量导入位置锚点\', () => importJSON(anchorEditor, value => {\n    const batch = resolveBatch(value);\n    if (!batch) return message(\'请输入包含位置锚点的 JSON 数组。\');\n    if (!batch.length) return message(\'没有待核验的位置锚点。\');\n    table(display,[\'输入序号\',\'结果\',\'位置或原因\'],batch.map((item,i) => [i+1,item.row?\'已定位\':\'未定位\',lineage(item)]));\n}), importGroup);\nconst notesGroup = elem(\'div\', undefined, tools), pointNotes = new Map();\nconst noteEditor = elem(\'textarea\', undefined, elem(\'label\',\'位置备注\',notesGroup));\nfunction editorPoint() { return physicalPoint(physicalInput.value); }\nfunction updateNote() {\n    const found = editorPoint();\n    noteEditor.value = found.row ? pointNotes.get(found.row.physical) ?? \'\' : \'\';\n}\nfunction focusPhysical(row) {\n    const target = row ? String(row.physical) : \'\';\n    if (target === physicalInput.value) return;\n    physicalInput.value = target;\n    updateNote();\n}\nphysicalInput.addEventListener(\'input\', updateNote);\nfor (const control of [entryChoice,hunkChoice]) {\n    control.addEventListener(\'change\', () => focusPhysical(null));\n}\nfunction noteAction(apply) {\n    clearOutput();\n    const found = editorPoint();\n    if (!found.row) return message(found.reason);\n    apply(found.row.physical);\n}\nbutton(\'保存位置备注\', () => noteAction(physical => {\n    if (!noteEditor.value.trim()) return message(\'请填写备注，或使用清除操作。\');\n    pointNotes.set(physical,noteEditor.value);\n    message(`已为补丁第 ${physical} 行保存会话备注。`);\n}), notesGroup);\nbutton(\'读取位置备注\', () => noteAction(physical => {\n    updateNote();\n    message(pointNotes.has(physical) ? `已读取补丁第 ${physical} 行的备注。` : `补丁第 ${physical} 行尚无备注。`);\n}), notesGroup);\nbutton(\'清除位置备注\', () => noteAction(physical => {\n    pointNotes.delete(physical);\n    updateNote();\n    message(`已清除补丁第 ${physical} 行的会话备注。`);\n}), notesGroup);\nconst notesSchema = \'hunkparcel.position-notes/1\';\nbutton(\'下载位置备注 JSON\', () => {\n    clearOutput();\n    if (!pointNotes.size) return message(\'请先保存至少一条位置备注。\');\n    const notes = [...pointNotes.entries()].sort(([a],[b]) => a-b).map(([physical,note]) => ({\n        anchor:anchorOf(physicalPoint(String(physical))),note}));\n    downloadJSON(\'hunkparcel-position-notes.json\',{schema:notesSchema,source_sha256:data.source_sha256,notes});\n    message(`已导出 ${notes.length} 条会话备注。`);\n}, notesGroup);\nconst notesImport = elem(\'textarea\',undefined,elem(\'label\',\'位置备注 JSON\',notesGroup));\nloadTextFile(\'打开位置备注文件\', notesImport, notesGroup);\nbutton(\'导入位置备注\', () => importJSON(notesImport, value => {\n    if (!value || value.schema !== notesSchema || !Array.isArray(value.notes)) return message(\'位置备注文件格式不正确。\');\n    const sameSource = value.source_sha256 === data.source_sha256;\n    const seen = new Set();\n    const result = value.notes.map((item,index) => {\n        if (!sameSource) return [index+1,\'未恢复\',\'补丁指纹不匹配。\'];\n        if (typeof item?.note !== \'string\' || !item.note.trim()) return [index+1,\'未恢复\',\'缺少有效备注文本。\'];\n        const found = resolveAnchor(item.anchor);\n        if (!found.row) return [index+1,\'未恢复\',found.reason];\n        const physical = found.row.physical;\n        if (seen.has(physical)) return [index+1,\'未恢复\',\'同一位置已接受前一条备注。\'];\n        seen.add(physical);\n        pointNotes.set(physical,item.note);\n        return [index+1,\'已恢复\',pointText(found)];\n    });\n    if (seen.size) updateNote();\n    if (result.length) table(display,[\'输入序号\',\'结果\',\'位置或原因\'],result);\n    else if (!sameSource) message(\'补丁指纹不匹配。\');\n    else message(\'文件中没有位置备注。\');\n}), notesGroup);\nconst distanceGroup = elem(\'div\',undefined,tools);\nconst leftDistance = field(\'起始补丁物理行\',distanceGroup), rightDistance = field(\'目标补丁物理行\',distanceGroup);\nfunction absoluteDistance(a,b) { const diff = BigInt(a)-BigInt(b); return String(diff < 0n ? -diff : diff); }\nbutton(\'比较两处坐标\', () => {\n    clearOutput();\n    const left = physicalPoint(leftDistance.value), right = physicalPoint(rightDistance.value);\n    if (!left.row || !right.row) return message(!left.row ? `起始位置：${left.reason}` : `目标位置：${right.reason}`);\n    message(pointText(left)); message(pointText(right));\n    const axes = [[\'补丁物理行\',absoluteDistance(left.row.physical,right.row.physical)]];\n    for (const [key,label] of [[\'old\',\'旧侧\'],[\'new\',\'新侧\']]) {\n        const reason = left.entry.id !== right.entry.id ? \'跨文件出现项\' : left.row[key] === null || right.row[key] === null ? \'至少一处缺侧\' : \'\';\n        axes.push([label,reason || absoluteDistance(left.row[key],right.row[key])]);\n    }\n    table(display,[\'侧别\',\'距离（行）或原因\'],axes);\n}, distanceGroup);\nbutton(\'生成位置交接单\', () => {\n    const report = $(\'printView\');\n    report.hidden = true;\n    report.replaceChildren();\n    importJSON(anchorEditor, value => {\n        const batch = resolveBatch(value);\n        if (!batch?.length) return message(\'请提供包含至少一个锚点的 JSON 数组。\');\n        report.hidden = false;\n        elem(\'h2\',\'补丁位置交接单\',report);\n        elem(\'p\',`补丁指纹：${data.source_sha256}`,report);\n        elem(\'p\',\'人工审阅：not_recorded。\',report);\n        const accepted = [], rejected = [];\n        for (const [i,item] of batch.entries()) {\n            if (item.row) accepted.push([i+1,item.entry.id,item.entry.path,item.hunk.hunk_index,...pointRow(item.row)]);\n            else rejected.push([i+1,item.reason]);\n        }\n        elem(\'p\',`已定位 ${accepted.length} 项；未定位 ${rejected.length} 项。`,report);\n        if (accepted.length) table(report,[\'输入序号\',\'出现项\',\'路径\',\'hunk\',\'补丁物理行\',\'旧侧行\',\'新侧行\',\'种类\'],accepted);\n        if (rejected.length) table(report,[\'未定位的输入序号\',\'原因\'],rejected);\n        button(\'打印位置交接单\', () => window.print(), report);\n        message(\'位置交接单已生成。\');\n    });\n}, importGroup);\n// new workbench actions\n}\nrender();\n</script></html>'

def save_workbench(path, html):
    """Publish complete UTF-8 HTML exclusively on the destination filesystem."""
    path = Path(path)
    payload = html.encode('utf-8')
    folder = tempfile.TemporaryDirectory(prefix='.workbench-save-', dir=path.parent,
                                         ignore_cleanup_errors=True)
    try:
        temporary = Path(folder.name) / 'workbench.html'
        temporary.write_bytes(payload)
        if os.name == 'nt':
            os.rename(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        try:
            folder.cleanup()
        except OSError:
            pass


def workbench_html(model):
    # Neutralize every HTML-sensitive character inside the data script.
    serialized = json.dumps(model, ensure_ascii=True, allow_nan=False)
    serialized = serialized.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return WORKBENCH_TEMPLATE.replace('DATASET', serialized)


def hunk_coordinates(hunk):
    """Return position and row kind without retaining unified diff text."""
    old, new = hunk['old_range'][0], hunk['new_range'][0]
    line_kinds = {' ': 'context', '-': 'delete', '+': 'add', '\\': 'eof'}
    result = []
    for physical, item in enumerate(hunk['lines'], hunk['physical_header'] + 1):
        kind = line_kinds[item[0]]
        old_number = new_number = None
        if kind in ('context', 'delete'):
            old_number = str(old)
            old += 1
        if kind in ('context', 'add'):
            new_number = str(new)
            new += 1
        result.append(dict(kind=kind, physical=physical, old=old_number, new=new_number))
    return result


def workbench_model(text, input_kind, source='local patch'):
    files = parse_diff(text, coordinates=True)
    hunks = hunk_rows(files)
    for row in hunks:
        original = files[row['file_index'] - 1]['hunks'][row['hunk_index'] - 1]
        line = original['physical_header']
        row['physical'] = [line, line + len(original['lines'])]
        row['coordinates'] = hunk_coordinates(original)
    rows = []
    for index, item in enumerate(workload_rows(files)):
        entry = files[index]
        path = entry['path']
        name = path.rsplit('/', 1)[-1]
        extension = '.' + name.rsplit('.', 1)[-1] if '.' in name and not name.startswith('.') else '(no extension)'
        item.update(id=entry['file_index'], order=index, category=change_type(entry),
                    directory=path.rsplit('/', 1)[0] if '/' in path else '(root)',
                    extension=extension, metadata=[m.replace('Binary payload omitted (metadata only)', 'Binary payload omitted (metadata only)') for m in entry['metadata']],
                    reason='二进制行工作量未知' if entry.get('binary') else
                    '已识别元数据（类别：' + change_type(entry) + '），没有文本 hunk',
                    hunks=[h for h in hunks if h['file_index'] == entry['file_index']],
                    caption='出现项 ' + str(entry['file_index']) + ' · +' + ('未知' if item['added'] is None else str(item['added'])) + ' / -' + ('未知' if item['deleted'] is None else str(item['deleted'])))
        if 'binary_regions' in entry:
            item['binary_regions'] = entry['binary_regions']
        rows.append(item)
    return dict(rows=rows, source=source, input_kind=input_kind, version=__version__,
                source_sha256=source_hash(text),
                patch_lines=text.replace('\r\n', '\n').count('\n') + int(not text.endswith('\n')),
                command='python hunkparcel.py change.diff --workbench review.html')


def workbench_run(args):
    if args.workbench is None:
        return None
    if any(value for key, value in vars(args).items() if key not in {'diff', 'demo', 'workbench'}):
        raise DiffError('workbench requires a full-source patch and no other operations')
    if args.demo == (args.diff is not None):
        raise DiffError('choose one diff path or --demo')
    text = DEMO_DIFF if args.demo else (sys.stdin.buffer.read() if args.diff == '-' else Path(args.diff).read_bytes()).decode('utf-8')
    model = workbench_model(text, 'synthetic-demo' if args.demo else 'user-diff', 'synthetic-demo' if args.demo else args.diff)
    save_workbench(args.workbench, workbench_html(model))
    sys.stdout.write('已保存离线工作台；请在本地打开新 HTML。人工审阅：not_recorded。\n')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--version', action='version', version='hunkparcel ' + __version__)
    parser.add_argument('diff', nargs='?', help='UTF-8 ordinary unified diff file')
    parser.add_argument('--hunks', action='store_true', help='show hunk indexes and ranges')
    parser.add_argument('--include', action='append', default=[], metavar='GLOB', help='include matching paths (repeatable)')
    parser.add_argument('--exclude', action='append', default=[], metavar='GLOB', help='exclude matching paths (repeatable)')
    parser.add_argument('--select', action='append', default=[], metavar='PATH:HUNK', help='extract exact path and one-based hunk (repeatable)')
    parser.add_argument('--budget', type=positive, metavar='BYTES', help='UTF-8 bytes per indivisible parcel')
    parser.add_argument('--json', action='store_true', help='emit JSON index with parcel details')
    parser.add_argument('--markdown', action='store_true', help='emit fenced Markdown review parcels')
    parser.add_argument('--output', type=Path, metavar='NEW_DIR', help='export Markdown parcels and manifest into a new directory')
    parser.add_argument('--group-depth', type=positive, metavar='N', help='keep first N path components in separate parcel groups')
    parser.add_argument('--context', type=nonnegative, metavar='N', help='retain N context lines around changes in review views')
    parser.add_argument('--locate', action='append', default=[], metavar='PATH:SIDE:LINE', help='select hunk containing an old/new side line')
    parser.add_argument('--fingerprints', type=Path, metavar='FILE', help='select every occurrence of listed content fingerprints')
    parser.add_argument('--verify', type=Path, metavar='DIR', help='verify exported manifest and parcel hashes without a diff')
    parser.add_argument('--coverage', type=Path, metavar='FILE', help='report unreviewed text hunk occurrences; exit 1 if incomplete')
    parser.add_argument('--coverage-template', action='store_true', help='emit a full-source coverage ledger template as JSON to stdout; reviewed is empty')
    parser.add_argument('--demo', action='store_true', help='use the built-in synthetic patch; no files required')
    parser.add_argument('--analyze', action='append', choices=sorted(ANALYZERS), default=[], help='JSON analysis mode; repeat to combine')
    parser.add_argument('--hunk-threshold', type=nonnegative, metavar='LINES', help='strict changed-line threshold for large-hunks (default 20)')
    parser.add_argument('--max-changed-lines', type=nonnegative, metavar='LINES', help='change-budget limit (default 100); unknown binary workload fails closed')
    parser.add_argument('--workbench', type=Path, metavar='NEW_HTML', help='generate offline interactive patch workbench; open HTML locally')
    major_arguments(parser)
    # ARGUMENTS
    args = parser.parse_args(argv)
    try:
        workbench_result = workbench_run(args)
        if workbench_result is not None:
            return workbench_result
        major_result = major_run(args)
        if major_result is not None:
            return major_result
        if args.demo and args.diff is not None:
            raise DiffError('--demo and a diff path are mutually exclusive')
        if args.analyze and any((args.verify, args.coverage, args.coverage_template, args.output, args.json, args.markdown,
                                     args.hunks, args.budget is not None, args.group_depth is not None, args.context is not None)):
            raise DiffError('--analyze combines with selectors, not legacy coverage/export/rendering operations')
        if args.verify and args.demo:
            raise DiffError('--verify is a standalone operation')
        if args.hunk_threshold is not None and 'large-hunks' not in args.analyze:
            raise DiffError('--hunk-threshold requires --analyze large-hunks')
        if args.max_changed_lines is not None and 'change-budget' not in args.analyze:
            raise DiffError('--max-changed-lines requires --analyze change-budget')
        # ANALYSIS_VALIDATION
        if args.verify:
            if args.coverage or args.coverage_template or args.diff is not None or any((args.include, args.exclude, args.select, args.locate,
                    args.fingerprints, args.output, args.json, args.markdown, args.hunks,
                    args.budget is not None, args.group_depth is not None, args.context is not None)):
                raise DiffError('--verify is a standalone operation')
            sys.stdout.write(json.dumps(verify_export(args.verify), indent=2) + '\n')
            return 0
        if args.diff is None and not args.demo:
            raise DiffError('diff file or --verify is required')
        # PRE_READ
        text = DEMO_DIFF if args.demo else (sys.stdin.buffer.read() if args.diff == '-' else Path(args.diff).read_bytes()).decode('utf-8')
        files = parse_diff(text)
        if args.coverage_template:
            if args.coverage or any((args.include, args.exclude, args.select, args.locate, args.fingerprints,
                    args.output, args.markdown, args.hunks, args.budget is not None,
                    args.group_depth is not None, args.context is not None)):
                raise DiffError('--coverage-template cannot be combined with coverage, selectors or rendering options')
            template = coverage_template(files, text)
            if args.demo:
                template['input_kind'] = 'synthetic-demo'
            sys.stdout.write(json.dumps(template, ensure_ascii=False, indent=2) + '\n')
            return 0
        if args.coverage:
            if any((args.include, args.exclude, args.select, args.locate, args.fingerprints,
                    args.output, args.markdown, args.hunks, args.budget is not None,
                    args.group_depth is not None, args.context is not None)):
                raise DiffError('--coverage cannot be combined with selectors or rendering options')
            report = coverage_report(files, text, args.coverage)
            if args.demo:
                report['input_kind'] = 'synthetic-demo'
            sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
            return 0 if report['complete'] else 1
        # BEFORE_SELECTION
        files = select_files(files, args)
        if args.select:
            args.hunks = True
        if args.output:
            args.markdown = True
        if args.locate:
            args.hunks = True
        if args.fingerprints:
            args.hunks = True
        if args.analyze or (args.demo and not any((args.hunks, args.json, args.markdown, args.output, args.select,
                                                   args.locate, args.fingerprints, args.budget is not None,
                                                   args.group_depth is not None, args.context is not None))):
            report = analysis_report(files, args, text)
            sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
            if 'change-budget' in report['analyses'] and not report['analyses']['change-budget']['passed']:
                return 1
            # ANALYSIS_EXIT
            return 0
        # AFTER_SELECTION
        output = render_stats(files, args)
        if args.select:
            for entry in files:
                output += '--- ' + (entry['old_path'] or '/dev/null') + '\n'
                output += '+++ ' + (entry['new_path'] or '/dev/null') + '\n'
                for hunk in entry['hunks']:
                    output += hunk['header'] + '\n' + '\n'.join(hunk['lines']) + '\n'
        if args.budget is not None:
            output = '\n'.join(p['content'] for p in make_parcels(files, args))
        if args.json:
            index = json_index(files, make_parcels(files, args), text)
            if args.demo:
                index['input_kind'] = 'synthetic-demo'
            output = json.dumps(index, ensure_ascii=False, indent=2) + '\n'
        if args.markdown and not args.json:
            output = '\n'.join(p['content'] for p in make_parcels(files, args))
        if args.output:
            manifest = export_parcels(args.output, make_parcels(files, args), text,
                                      input_kind='synthetic-demo' if args.demo else None)
            output = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
        # OUTPUT
        sys.stdout.write(output)
        return 0
    except (OSError, UnicodeError, ValueError) as error:
        if args.workbench is not None or args.policy is not None or args.group_demo or args.fail_unassigned or args.save_index is not None or args.compare_index is not None or args.revision_demo or args.fail_new_unassigned or args.index_markdown or args.analyze:
            parser.error('invalid analysis input or options; validate the diff locally with legacy commands')
        parser.error(str(error))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', newline='\n')
        sys.stderr.reconfigure(encoding='utf-8', newline='\n')
    raise SystemExit(main())
