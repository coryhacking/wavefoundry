"""Exercise the Plan arc CLI, lifecycle companion and containment boundary."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import arc_walkthrough as guide
import record_paths
import vocabulary_profile as vocab

RECORD = vocab.RECORD_FILENAME
EXAMPLE = f"""# Neighborhood garden

Status: planned
Last verified: 2026-12-17

Record ID: `abc12-arc garden`

## Outcome

Grow vegetables in the school yard.

## Boundaries

The school supplies land. Volunteers supply tools.

## Decision

Use raised beds because the soil drains poorly.

## Alternatives

A greenhouse would need power.

## Workflow

1. Invite neighbors
2. Choose a site
3. Plant seeds

## Example

A volunteer signs up for Saturday.

## Path

Build one bed before adding more.

## Delivery waves

| Wave | Status | Evidence |
| --- | --- | --- |

## Evidence limits

[Prior study](../../deliveries/old12%20trial/{RECORD}) covers a different school.

## Next step

Ask the school to approve the site.
"""
ROW = f'| [First bed](../../deliveries/abc34%20bed/{RECORD}) | planned | Site visit |'
LINKED = EXAMPLE.replace('\n## Evidence limits', ROW + '\n\n## Evidence limits')


class Walkthrough(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.enterContext(patch.multiple(record_paths, WAVES_ROOT='docs/deliveries', ARCS_ROOT='docs/arcs'))
        self.enterContext(patch.multiple(vocab, ARC_NAME='Arc', ARC_KIND='arc', CONTAINER_NAME_PLURAL='Waves'))
        self.source = self.root / 'docs/arcs/abc12 garden/arc.md'
        self.source.parent.mkdir(parents=True)
        self.source.write_text(EXAMPLE, encoding='utf-8')
        self.page = self.source.with_suffix('.html')
        self.wave = self.root / record_paths.WAVES_ROOT / 'abc34 bed' / RECORD
        self.wave.parent.mkdir(parents=True)
        self.status('planned')

    def status(self, status):
        self.wave.write_text(f'# Record\n\nStatus: {status}\nwave-id: `abc34 bed`\n', encoding='utf-8')

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return guide.main(['--root', str(self.root), *args])

    def test_offline_preview_repeat_and_rebuild(self):
        self.assertEqual(self.cli(), 0)
        self.assertEqual(self.cli('--check'), 1)
        self.assertFalse(self.page.exists())
        self.assertEqual(self.source.read_text(), EXAMPLE)
        self.assertEqual(self.cli('--write'), 0)
        data = self.page.read_bytes()
        self.assertIn(b'No Waves linked', data)
        self.assertIn(b'<li>Plant seeds</li>', data)
        self.assertEqual(self.cli('--write'), 0)
        self.assertEqual(self.page.read_bytes(), data)
        self.assertEqual(self.cli('--check'), 0)
        self.assertEqual(self.source.read_text().count('](arc.html)'), 1)
        self.page.write_bytes(data + b'edit')
        for mode in ('--write', '--check'):
            self.assertEqual(self.cli(mode), 1)
            self.assertEqual(self.page.read_bytes(), data + b'edit')
        self.assertEqual(self.cli('--rebuild', '--arc', 'abc12'), 0)
        self.assertEqual(self.page.read_bytes(), data)

    def test_setext_heading_ends_delivery_membership(self):
        for underline in ('---', '==='):
            for heading in ('Historical examples', r'History \| examples', 'History | examples'):
                text = LINKED.replace('## Delivery waves', f'## Delivery waves\n\n{heading}\n{underline}')
                self.assertFalse(guide.parse(text).members)

    def test_failed_backlink_preserves_prior_page_and_concurrent_edits(self):
        self.cli('--write')
        original = self.page.read_bytes()
        revised = EXAMPLE.replace('vegetables', 'fruit').encode()
        self.source.write_bytes(revised)
        publish = guide.Snapshot.publish
        for concurrent in (False, True):
            def fail_source(snapshot, root, path, data):
                if path == self.source:
                    if concurrent:
                        self.page.write_bytes(b'operator edit')
                    raise OSError('backlink refused')
                publish(snapshot, root, path, data)

            with patch.object(guide.Snapshot, 'publish', fail_source):
                with self.assertRaisesRegex(OSError, 'backlink refused'):
                    guide._process(self.root, self.source, 'write', '')
            self.assertEqual(self.source.read_bytes(), revised)
            self.assertEqual(self.page.read_bytes(), b'operator edit' if concurrent else original)

    def test_status_and_failed_refresh(self):
        self.source.write_text(LINKED)
        self.assertEqual(self.cli('--write'), 0)
        original = self.page.read_bytes()
        self.assertIn(b'First bed', original)
        self.status('closed')
        self.assertEqual(self.cli('--check'), 1)
        self.assertEqual(guide.refresh_wave(self.root, 'old12'), [])
        self.assertEqual(self.page.read_bytes(), original)
        with patch.object(guide.contained_files, 'write_contained_bytes', side_effect=OSError('denied')):
            self.assertIn('--check', guide.refresh_wave(self.root, 'abc34')[0])
        self.assertEqual(self.page.read_bytes(), original)
        self.assertIn('Status: closed', self.wave.read_text())
        self.assertEqual(guide.refresh_wave(self.root, 'abc34 bed'), [])
        self.assertIn('Record differs from summary: planned', self.page.read_text())
        self.assertIn('<strong>closed</strong>', self.page.read_text())
        self.assertEqual(self.cli('--check'), 0)

    def test_ambiguous_missing_and_invalid(self):
        self.source.write_text(LINKED)
        dup = self.wave.parent.with_name('abc34 other')
        dup.mkdir()
        other = dup / self.wave.name
        other.write_bytes(self.wave.read_bytes())
        for state in ('duplicate', 'invalid', 'absent'):
            if state == 'invalid':
                other.unlink()
                self.status('closed\nStatus: active')
            if state == 'absent':
                self.wave.unlink()
            self.assertEqual(self.cli('--write'), 0)
            self.assertIn('<strong>unknown</strong>', self.page.read_text())

    def test_custom_and_legacy(self):
        legacy = self.source.with_name('abc12-arc garden.md')
        self.source.rename(legacy)
        legacy.write_text(LINKED.replace('Delivery waves', 'History'))
        self.assertIn('confirm delivery mapping', next(iter(guide.run(self.root).values())))
        page = legacy.with_suffix('.html')
        self.assertEqual(self.cli('--write'), 1)
        self.assertFalse(page.exists())
        page.write_bytes(b'custom')
        self.assertEqual(self.cli('--arc', 'abc12', '--rebuild'), 1)
        self.assertEqual(page.read_bytes(), b'custom')

    def test_renamed(self):
        new = self.root / 'docs/goals/abc12 garden/goal.md'
        new.parent.mkdir(parents=True)
        new.write_text(LINKED.replace('-arc ', '-goal ').replace('Delivery waves','Delivery releases')
                       .replace('| Wave |', '| Release |').replace('deliveries/', 'releases/').replace(f'/{RECORD}','/release.md'))
        target = self.root / 'docs/releases/abc34 bed/release.md'
        target.parent.mkdir(parents=True)
        target.write_text('Status: closed\n')
        with patch.multiple(record_paths, ARCS_ROOT='docs/goals', WAVES_ROOT='docs/releases'), patch.multiple(
            vocab, ARC_KIND='goal', ARC_NAME='Goal', CONTAINER_NAME='Release', CONTAINER_NAME_PLURAL='Releases',
            RECORD_FILENAME='release.md'):
            self.assertEqual(self.cli(), 0)
            self.assertEqual(self.cli('--write'), 0)
            self.assertIn('<strong>closed</strong>', new.with_suffix('.html').read_text())

    def test_hostile_source(self):
        self.source.write_text(LINKED.replace(f'../../deliveries/abc34%20bed/{RECORD}', 'javascript:alert')
                               + '\n<script>alert(1)</script>\n## Private transcript\nSECRET\n')
        self.assertEqual(self.cli('--write'), 0)
        page = self.page.read_text()
        for bad in ('SECRET', '<script>alert', 'href="javascript:'):
            self.assertNotIn(bad, page)
        self.assertIn('<strong>unknown</strong>', page)
        self.assertFalse(guide.parse('# Test\n~~~\n' + LINKED + '\n~~~').members)

    def test_refuse_links(self):
        try:
            self.page.symlink_to(self.wave)
        except OSError as exc:
            self.skipTest(str(exc))
        before = self.wave.read_bytes()
        self.assertEqual(self.cli('--write'), 1)
        self.assertEqual(self.wave.read_bytes(), before)
        self.assertEqual(self.source.read_text(), EXAMPLE)

    def test_membership_is_limited_to_direct_table(self):
        historical = LINKED.replace('| Wave |', '### Historical examples\n\n| Wave |')
        self.assertFalse(guide.parse(historical).members)
        free = f'- [First](../../deliveries/abc34%20bed/{RECORD})'
        for text in ('# Garden\n## Delivery waves\n' + free, EXAMPLE + '\n## Delivery waves\n' + free):
            record = guide.parse(text)
            self.assertFalse(record.mapped)
            self.assertIn(f'../../deliveries/abc34%20bed/{RECORD}', record.candidates)
            self.source.write_text(text)
            self.assertEqual(self.cli('--write'), 1)
            self.assertFalse(self.page.exists())

    def test_comments_and_unmatched_brackets(self):
        record = guide.parse(EXAMPLE + '\n<!-- public --> <!--\nSECRET\n-->\n' + '[' * 64000)
        self.assertNotIn('SECRET', repr(record))
        self.assertEqual(len(record.sections[-1].lines[-1]), 64000)

    def test_in_place_edit_during_publication(self):
        self.source.write_text(LINKED)
        self.assertEqual(self.cli('--write'), 0)
        self.status('closed')
        def edit(stage):
            if stage == 'publish':
                self.page.write_bytes(b'local edit')
        with patch.object(guide.contained_files, '_checkpoint', side_effect=edit):
            self.assertIn('--check', guide.refresh_wave(self.root, 'abc34')[0])
        self.assertEqual(self.page.read_bytes(), b'local edit')
