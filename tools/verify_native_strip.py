"""Reject native stripping that changes runtime sections or dynamic interfaces."""
from pathlib import Path
import json
import struct
import sys


def read_elf(path):
    data = path.read_bytes()
    header = struct.unpack_from('<16sHHIQQQIHHHHHH', data)
    assert header[0][:6] == b'\x7fELF\x02\x01' and header[2] == 183
    rows = [struct.unpack_from('<IIQQQQIIQQ', data, header[6] + n * header[11]) for n in range(header[12])]
    strings = rows[header[13]]
    names = data[strings[4]:strings[4] + strings[5]]
    sections = {}
    for row in rows[1:]:
        name = names[row[0]:].split(b'\0', 1)[0].decode()
        sections[name] = (row[1:], b'' if row[1] == 8 else data[row[4]:row[4] + row[5]])
    return data, header, sections


def verify(before, after):
    left, lh, ls = read_elf(before)
    right, rh, rs = read_elf(after)
    for index in set(range(len(lh))) - {6, 12, 13}:
        assert lh[index] == rh[index], ('ELF header changed', index)
    assert left[lh[5]:lh[5] + lh[9] * lh[10]] == right[rh[5]:rh[5] + rh[9] * rh[10]], 'Program headers changed'
    allocated = {name for name, (row, _) in ls.items() if row[1] & 2}
    assert allocated == {name for name, (row, _) in rs.items() if row[1] & 2}
    for name in allocated:
        assert ls[name] == rs[name], 'Runtime section changed: ' + name
    assert ls.keys() - rs.keys() == {'.symtab', '.strtab'} and not rs.keys() - ls.keys()
    assert all(not ls[name][0][1] & 2 for name in ('.symtab', '.strtab'))
    for name in ls.keys() & rs.keys() - {'.shstrtab'}:
        assert ls[name][1] == rs[name][1], 'Section contents changed: ' + name
    for name in (b'native_init', b'Java_io_github_saycm_huyaplus_NativeP2pGuard_configure',
                 b'Java_io_github_saycm_huyaplus_NativeP2pGuard_snapshot'):
        assert b'\0' + name + b'\0' in rs['.dynstr'][1], name
    return {'runtime_sections_identical': len(allocated), 'program_headers_identical': True,
            'only_removed_sections': ['.symtab', '.strtab'], 'saved_bytes': len(left) - len(right)}


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
