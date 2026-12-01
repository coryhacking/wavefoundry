"""Verify prior-source retention and authored effects independently of Upgrade."""
import argparse
import difflib
import hashlib
import io
import re
import zipfile
from pathlib import Path

from guide_links import links_to


def verify(target, evidence, before, prior_zip, incoming_zip):
    with zipfile.ZipFile(incoming_zip) as envelope:
        member = 'upgrade/payload/' + incoming_zip.name
        with zipfile.ZipFile(io.BytesIO(envelope.read(member))) as incoming, zipfile.ZipFile(prior_zip) as previous:
            changed = []
            for relative in incoming.namelist():
                if not re.fullmatch(r'\.wavefoundry/framework/docs/engineering-[^/]+\.md',relative):
                    continue
                name = Path(relative).name
                old = previous.read(relative)
                new = incoming.read(relative)
                assert (evidence / 'prior' / name).read_bytes() == old, name
                assert (target / relative).read_bytes() == new, name
                local_name = 'README.md' if name == 'engineering-principles.md' else name
                local = target / 'docs/principles' / local_name
                old_body = old.replace(b'(../seeds/', b'(../../.wavefoundry/framework/seeds/')
                new_body = new.replace(b'(../seeds/', b'(../../.wavefoundry/framework/seeds/')
                before_bytes = (before / local_name).read_bytes()
                if old != new:
                    changed.append(local_name)
                    def project_bytes(body):
                        return body.replace(b'Owner: Engineering', b'Owner: Service maintainers') + b'\nPreserve the [service retention policy](retention.md).\n'
                    assert before_bytes == project_bytes(old_body), name
                    assert local.read_bytes() == project_bytes(new_body), name
                else:
                    assert local.read_bytes() == before_bytes == new_body, name
                print(local_name,hashlib.sha256(local.read_bytes()).hexdigest()[:14])
            assert set(changed) == {'README.md','engineering-safe-retry.md'}
    assert (target/'docs/principles/retention.md').read_bytes() == (before/'retention.md').read_bytes()
    guide=(target/'docs/principles/README.md').resolve()
    for rel in ('AGENTS.md','docs/prompts/implement-wave.prompt.md'):
        path=target/rel
        first=(before/path.name).read_bytes().splitlines(True)
        current=path.read_bytes().splitlines(True)
        seq=difflib.SequenceMatcher(None,first,current,autojunk=False)
        assert all(op in ('equal','insert') for op,*_ in seq.get_opcodes()), rel
        assert links_to(path, path.read_text(), guide), rel
    role=target/'docs/agents/code-reviewer.md'
    assert re.search(r'^Role:\s+code-reviewer$',role.read_text(),re.M)
    assert all('Role: ' not in p.read_text() for p in (target/'docs/principles').glob('*.md'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('target','evidence','before','prior_zip','incoming_zip'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    verify(**vars(args))
