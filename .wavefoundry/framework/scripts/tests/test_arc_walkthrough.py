"""Exercise the Plan arc CLI, lifecycle companion and containment boundary."""
import contextlib
import io
from pathlib import Path
import re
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
        self.page = self.source.with_name('arc-garden.html')
        self.wave = self.root / record_paths.WAVES_ROOT / 'abc34 bed' / RECORD
        self.wave.parent.mkdir(parents=True)
        self.status('planned')

    def status(self, status):
        self.wave.write_text(f'# Record\n\nStatus: {status}\nwave-id: `abc34 bed`\n', encoding='utf-8')

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return guide.main(['--root', str(self.root), *args])

    def render_examples(self, markdown):
        self.source.write_text(EXAMPLE + '\n## Examples\n\n' + markdown, encoding='utf-8')
        self.assertEqual(self.cli('--write'), 0)
        return self.page.read_text(encoding='utf-8')

    def test_independent_storyboards(self):
        header = '| Screen | User sees | Action | Open question |\n| --- | --- | --- | --- |\n'
        sequences = [('Welcome', 'Choose bed'), ('Schedule', 'Confirm visit')]
        page = self.render_examples('\n\n## Second sequence\n\n'.join(
            header + '\n'.join(f'| {title} | Map {title} | Select {title} | Why {title}? |'
                               for title in titles)
            for titles in sequences))
        boards = page.split('class="storyboard"')[1:]
        self.assertEqual(len(boards), 2)
        for board, titles in zip(boards, sequences):
            board = board.split("<summary>View as a table<", 1)[0]
            screens = re.findall(r'<details\b([^>]*)>(.*?)</details>', board, re.S)
            self.assertEqual(len(screens), 2)
            for index, (attrs, body) in enumerate(screens):
                title = titles[index]
                self.assertEqual(bool(re.search(r'\bopen\b', attrs)), index == 0)
                self.assertRegex(body, rf'<summary\b[^>]*>.*?{title}.*?</summary>')
                for value in (f'Map {title}', f'Select {title}', f'Why {title}?'):
                    self.assertIn(value, body)
                    self.assertTrue(any(value in table for table in re.findall(
                        r'<table\b.*?</table>', page, re.S)))

    def test_research_cards_and_inert_examples(self):
        evidence = """| Evidence | Source | Limitation | Next check |
| --- | --- | --- | --- |
| Three visits | abc34 bed | One site | Repeat survey |
| Two replies | <script>probe()</script> | Small sample | Interview growers |"""
        concept = """| Screen | User sees | Action | Open question |
| --- | --- | --- | --- |
| <img src=x> | Garden | Pick | When? |"""
        public = evidence + '\n\n### Concept\n\n' + concept
        adjacent = self.render_examples(evidence + '\n\n' + concept)
        self.assertEqual(adjacent.count('class="research"'), 1)
        self.assertEqual(adjacent.count('class="storyboard"'), 1)
        page = self.render_examples(public + '\n\n## Private notes\n\n' +
                                    public.replace('Three visits', 'Hidden study')
                                          .replace('Garden', 'Hidden screen'))
        self.assertNotIn('Hidden study', page)
        self.assertNotIn('Hidden screen', page)
        self.assertIn('No Waves linked', page)
        self.assertNotIn('<script>probe()', page)
        self.assertNotIn('<img src=x>', page)
        self.assertEqual(page.count('class="research"'), 1)
        self.assertEqual(page.count('class="storyboard"'), 1)
        tables = re.findall(r'<table\b.*?</table>', page, re.S)
        cards = re.sub(r'<table\b.*?</table>', '', page.split('class="research"')[1], flags=re.S)
        for value in ('Three visits', 'abc34 bed', 'One site', 'Repeat survey',
                      'Two replies', '&lt;script&gt;probe()&lt;/script&gt;', 'Small sample',
                      'Interview growers'):
            self.assertIn(value, cards)
            self.assertTrue(any(value in table for table in tables))
        self.assertIn('&lt;img src=x&gt;', page)
        self.assertEqual(self.cli('--write'), 0)
        self.assertEqual(self.page.read_bytes(), page.encode())

    def test_only_exact_complete_schemas_receive_special_treatment(self):
        for schema in (['Screen', 'User sees', 'Action', 'Open question'],
                       ['Evidence', 'Source', 'Limitation', 'Next check']):
            rows = ['Visible example', 'Sample', 'Choice', 'Check']
            for headers, cells in [
                ([schema[0].lower(), *schema[1:]], rows),
                ([*schema[:3], schema[2]], rows),
                ([*schema[:3], ''], rows),
                ([*schema[:3], 'Notes'], rows),
                (schema[::-1], rows),
                (schema[:3], rows[:3]),
                (schema, rows[:3]),
                (schema, rows + ['Extra']),
                (schema, rows[:3] + ['']),
                (schema, rows[:2] + ['', rows[3]]),
            ]:
                with self.subTest(headers=headers, cells=cells):
                    page = self.render_examples('\n'.join(
                        '| ' + ' | '.join(row) + ' |'
                        for row in (headers, ['---'] * len(headers), cells)))
                    self.assertIn('Visible example', page)
                    self.assertNotIn('class="storyboard"', page)
                    self.assertNotIn('class="research"', page)

    def test_empty_outer_cells_do_not_shift_schema(self):
        for header in ('|Screen|User sees|Action|Open question|',
                       '|Evidence|Source|Limitation|Next check|'):
            for row in ('||Claim|Site|Small|Repeat|', '|Claim|Site|Small|Repeat||'):
                with self.subTest(header=header, row=row):
                    page = self.render_examples(header + '\n|---|---|---|---|\n' + row)
                    self.assertIn('Claim', page)
                    self.assertNotIn('class="research"', page)
                    self.assertNotIn('class="storyboard"', page)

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
        self.assertEqual(self.source.read_text().count('](arc-garden.html)'), 1)
        self.page.write_bytes(data + b'edit')
        for mode in ('--write', '--check'):
            self.assertEqual(self.cli(mode), 1)
            self.assertEqual(self.page.read_bytes(), data + b'edit')
        self.assertEqual(self.cli('--rebuild', '--arc', 'abc12'), 0)
        self.assertEqual(self.page.read_bytes(), data)

    def generate(self, source):
        self.source.write_text(source, encoding='utf-8')
        self.assertEqual(self.cli('--write'), 0)
        return self.page.read_text(encoding='utf-8')

    def table_rows(self, page):
        return [
            tuple(re.sub(r'<[^>]+>', '', cell).strip() for cell in
                  re.findall(r'<t[hd]\b[^>]*>(.*?)</t[hd]>', row, re.S))
            for table in re.findall(r'<table\b[^>]*>(.*?)</table>', page, re.S)
            for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', table, re.S)
        ]

    def test_directed_tables_preserve_fork_join_and_human_handoffs(self):
        edges = [
            ('Intake', 'requests review', 'Reviewer'),
            ('Intake', 'requests estimate', 'Builder'),
            ('Reviewer', 'sends decision', 'Owner'),
            ('Builder', 'quotes cost', 'Owner'),
        ]
        source = re.sub(r'(?s)## Workflow.*?(?=## Example)', '', EXAMPLE)
        for heading in ('Architecture', 'Roadmap', 'Handoffs', 'Site approvals'):
            with self.subTest(heading=heading):
                record = source + f'\n## {heading}\n\nWho approves the site?\n\n'
                record += '| From | Interaction | To |\n| --- | --- | --- |\n'
                record += ''.join('| ' + ' | '.join(edge) + ' |\n' for edge in edges)
                self.assertFalse(guide.parse(record).steps)
                page = self.generate(record)
                rows = self.table_rows(page)
                start = rows.index(('From', 'Interaction', 'To')) + 1
                self.assertEqual(rows[start:start + len(edges)], edges)
                self.assertEqual(page.count('class="edge fork"'), 2)
                self.assertEqual(page.count('class="edge join"'), 2)
                self.assertIn('Who approves the site?', page)
                for tip in ('Read the outcome', 'Consider the decision', 'Check delivery evidence',
                            'Choose the next step'):
                    self.assertNotIn(tip, page)

    def test_decision_and_workflow_detail(self):
        source = EXAMPLE.replace('Choose a site', 'Inspect soil — If flooded, retry uphill.')
        page = self.generate(source.replace('## Alternatives', """| Choice | Cost |
| --- | --- |
| Raised beds | More lumber |

## Alternatives"""))
        rows = self.table_rows(page)
        self.assertIn(('Choice', 'Cost'), rows)
        self.assertIn(('Raised beds', 'More lumber'), rows)
        self.assertIn('<li><h3>Inspect soil</h3><p>If flooded, retry uphill.</p></li>', page)
        self.assertIn('<li>Invite neighbors</li>', page)
        self.assertIn('Ask the school to approve the site.', page)

    def test_measures_only_scale_valid_observations(self):
        header = '\n## Measures\n\n| Measure | Observed | Scale |\n| --- | --- | --- |\n'
        for observed, scale in [('0', '10'), ('2.5', '12.5'), ('10', '10'), ('unknown', '10'),
                                ('-1', '10'), ('11', '10'), ('5 ms', '10'), ('5', '10 ms'),
                                ('0', '0'), ('3', '-5'), ('1', 'unknown'), ('NaN', '10')]:
            with self.subTest(observed=observed, scale=scale):
                page = self.generate(EXAMPLE + header + f'| Delay (ms) | {observed} | {scale} |\n')
                meters = re.findall(r'<meter\b[^>]*>', page)
                if observed in ('0', '2.5', '10') and scale in ('10', '12.5'):
                    self.assertEqual(len(meters), 1)
                    attrs = dict(re.findall(r'''(value|max)=["']([^"']+)["']''', meters[0]))
                    self.assertEqual(float(attrs['value']), float(observed))
                    self.assertEqual(float(attrs['max']), float(scale))
                else:
                    self.assertFalse(meters)
                    self.assertIn(('Delay (ms)', observed, scale), self.table_rows(page))

    def test_private_subtrees_and_malformed_boundary(self):
        page = self.generate(EXAMPLE + """
## Private hidden-title
Status: hidden-status
Last verified: hidden-date
### Architecture
| From | Interaction | To |
| --- | --- | --- |
| hidden-from | hidden-label | hidden-to |

#### Nested
hidden-body
## Public findings
Visible again
### Agent notes
hidden-notes
#### More
hidden-child
### Public sibling
Visible sibling
##Private
hidden-malformed
## Public looking
hidden-tail
""")
        self.assertNotIn('hidden-', page)
        self.assertIn('Visible again', page)
        self.assertIn('Visible sibling', page)

    def test_commented_private_boundaries(self):
        for heading in ('## Private <!-- internal -->', '##Private <!-- internal -->',
                        '## Pri<!-- note -->vate', 'Private <!-- note -->\n---',
                        '## Agent notes <!-- note\ncontinued -->',
                        'Private <!-- note\ncontinued -->\n---',
                        '####### Private', '####### Private <!-- note -->'):
            with self.subTest(heading=heading):
                page = self.render_examples(
                    'Public start\n' + heading + '\nhidden-body\n###### Child\nhidden-child'
                    '\n|Screen|User sees|Action|Open question|\n|---|---|---|---|\n|hidden-screen|B|C|D|'
                    '\n\n|Evidence|Source|Limitation|Next check|\n|---|---|---|---|\n|hidden-claim|B|C|D|'
                    '\n## Public sibling\nVisible again')
                self.assertIn('Public start', page)
                self.assertNotIn('hidden-', page)
                self.assertEqual('Visible again' in page, not heading.startswith(('##Private', '#######')))

    def test_closed_and_missing_records_with_unproven_outcome(self):
        self.status('closed')
        missing = ROW.replace('abc34', 'xyz89').replace('First bed', 'Second bed')
        source = LINKED.replace(ROW, ROW + '\n' + missing) + '\n## Results\n\nHarvest unverified.\n'
        self.assertEqual(len(guide.parse(source).members), 2)
        page = self.generate(source)
        for count in ('Waves · 2 linked', '1 closed', '1 unknown'):
            self.assertIn(count, page)
        for label in ('First bed', 'Second bed', '<strong>closed</strong>', '<strong>unknown</strong>',
                      'Record differs from summary: planned', 'Harvest unverified.', '2026-12-17'):
            self.assertIn(label, page)

    def test_standalone_overview_design(self):
        page = self.generate(EXAMPLE)
        for token in ('Arc overview', 'Neighborhood garden', 'Wavefoundry', 'prefers-color-scheme',
                      'prefers-reduced-motion', '@media print', ':focus', '<nav', 'M4.14 86h16',
                      '#008383', '#064766', '#80F4DB', '#50AEFA'):
            self.assertIn(token.lower(), page.lower())
        self.assertGreaterEqual(page.count('<linearGradient'), 2)
        links = re.findall(r'''<a\b[^>]*href=["']#([^"']*)["'][^>]*>(.*?)</a>''', page, re.S)
        self.assertTrue(any('Wavefoundry' in body and (not target or f'id="{target}"' in page)
                            for target, body in links))
        self.assertNotRegex(page, r'(?i)<(?:script|img)\b[^>]*\bsrc=(?!["\x27]data:)|@import\b')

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

    def test_old_generated_link_migrates_only_on_explicit_write(self):
        self.source.write_text(LINKED)
        self.assertEqual(self.cli('--write'), 0)
        previous = self.source.with_suffix('.html')
        self.page.rename(previous)
        self.source.write_text(self.source.read_text().replace(self.page.name, previous.name))
        self.status('closed')
        self.assertEqual(guide.refresh_wave(self.root, 'abc34'), [])
        self.assertIn('<strong>closed</strong>', previous.read_text())
        self.assertEqual(self.cli('--check'), 1)
        self.assertFalse(self.page.exists())
        saved = previous.read_bytes()
        self.assertEqual(self.cli('--write'), 0)
        self.assertEqual(previous.read_bytes(), saved)
        self.assertEqual(self.source.read_text().count('Open the offline walkthrough'), 1)
        self.assertIn('](arc-garden.html)', self.source.read_text())
        self.assertEqual(self.cli('--check'), 0)

    def test_migration_changes_only_the_standalone_header_link(self):
        old = '[Open the offline walkthrough](arc.html)'
        source = f'# Garden\r\nSee {old}\r\n{old}\r\n## History\r\n{old}\r\n'
        expected = source.replace(f'\r\n{old}\r\n##', f'\r\n{old.replace("arc.html", self.page.name)}\r\n##')
        self.assertEqual(guide._backlink(source.encode(), self.page.name, 'arc.html'), expected.encode())

    def test_legacy_markdown_uses_the_same_shareable_filename(self):
        legacy = self.source.with_name('abc12-arc garden.md')
        self.source.rename(legacy)
        self.assertEqual(self.cli('--write'), 0)
        self.assertTrue(self.page.exists())
        self.assertIn('](arc-garden.html)', legacy.read_text())
        self.assertFalse(legacy.with_suffix('.html').exists())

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
            self.assertIn('<strong>closed</strong>', new.with_name('goal-garden.html').read_text())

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
