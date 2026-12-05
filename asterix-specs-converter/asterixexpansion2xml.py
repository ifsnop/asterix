#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convert an asterix-specs Reserved Expansion Field definition (JSON, current asterix-specs format,
"tag": "AsterixExpansion") into the <DataItem id="RE"> of this project's XML definitions.

  python3 asterixexpansion2xml.py REF.json
      print the RE DataItem only
  python3 asterixexpansion2xml.py REF.json --base asterix_catNNN_x_y.xml [-o out.xml]
      print (or write to out.xml) a copy of base.xml whose RE DataItem, and the comment right
      before it, are replaced by the generated one; if base.xml has no RE DataItem, it is added
      before the first <UAP>. Everything else in base.xml is copied byte for byte.

Running it again with --base on its own output gives the same file, so it also checks that a
committed definition is up to date (tests/run_tests.sh section "specs").

Mapping (see README.md): Compound -> <Compound> (top-level FSPEC of fspecByteSize bytes without FX,
nested ones extended with FX), Group/Element -> <Fixed>, Extended -> <Variable>, Repetitive with a
1-byte counter -> <Repetitive>, Spare -> spare bits with <BitsConst>0, ContentTable -> <BitsValue>,
ContentQuantity -> <BitsUnit scale min max> (+ encode="signed"), StringOctal/Ascii/ICAO -> encode.
Anything else (Dependent rules, Explicit, RepetitiveFx, Bds, ...) stops with an error that names
the item, instead of writing a definition that would decode wrongly.

Requires Python 3.6 or later, standard library only.
"""
import argparse
import json
import os
import re
import sys
from decimal import Decimal, getcontext
from fractions import Fraction
from xml.sax.saxutils import escape

getcontext().prec = 60

# units as written in the other XML definitions (ASCII)
UNITS = {'°': 'deg', 'm²': 'm2', 'dBm²': 'dBm2'}
STRINGS = {'StringOctal': 'octal', 'StringAscii': 'ascii', 'StringICAO': '6bitschar'}
INDENT = '    '


class ConversionError(Exception):
    pass


class Writer(object):
    def __init__(self):
        self.lines = []

    def __call__(self, level, text):
        self.lines.append(INDENT * level + text)

    def text(self):
        return '\n'.join(self.lines) + '\n'


def number(n):
    t, c = n['tag'], n['contents']
    if t == 'NumInt':
        return Fraction(c)
    if t == 'NumPow':
        return Fraction(c['base']) ** c['exponent']
    if t == 'NumDiv':
        return number(c['numerator']) / number(c['denominator'])
    raise ConversionError('unknown number type ' + t)


def decimal_text(f):
    """Exact decimal text of a fraction with a terminating expansion (no exponent)."""
    d = Decimal(f.numerator) / Decimal(f.denominator)
    if d * f.denominator != f.numerator:
        d = Decimal(float(f))  # not terminating (e.g. 1/3): closest double
    s = format(d, 'f')
    if '.' in s:
        s = s.rstrip('0').rstrip('.')
    return s


def one_line(s):
    """Single line of text for XML: whitespace collapsed, surrounding quotes dropped."""
    return escape(' '.join(s.split()).strip('"').strip())


def first_line(s):
    return s.strip().split('\n')[0] if s else ''


def context_free(rule, path):
    if rule['tag'] != 'ContextFree':
        raise ConversionError('%s: %s rules are not supported' % (path, rule['tag']))
    return rule['contents']


class Converter(object):
    def __init__(self, root, source_name):
        if root.get('tag') != 'AsterixExpansion':
            raise ConversionError('not a Reserved Expansion Field definition (tag %r, expected '
                                  '"AsterixExpansion"); full category definitions are not supported'
                                  % root.get('tag'))
        self.root = root['contents']
        self.source = source_name
        self.w = Writer()

    # ---- bit fields of a fixed-length part: list of (size, kind, payload)

    def member_fields(self, m, path):
        """Member of a Group or Extended: tagged Item / Spare, or None (FX of an Extended)."""
        if m is None:
            return [(1, 'fx', None)]
        if m['tag'] == 'Spare':
            return [(m['contents'], 'spare', None)]
        if m['tag'] == 'Item':
            return self.item_fields(m['contents'], path)
        raise ConversionError('%s: unexpected member %s' % (path, m['tag']))

    def item_fields(self, item, path):
        path = path + '/' + item['name']
        v = context_free(item['rule'], path)
        title = item.get('title') or first_line((item.get('documentation') or {}).get('description'))
        if v['tag'] == 'Element':
            return [(v['contents']['bitSize'], 'element', (item['name'], title, v['contents'], path))]
        if v['tag'] == 'Group':
            fields = []
            for m in v['contents']:
                fields += self.member_fields(m, path)
            return fields
        raise ConversionError('%s: %s inside a fixed-length part is not supported' % (path, v['tag']))

    def bits(self, level, fields, total):
        w = self.w
        pos = total
        for size, kind, payload in fields:
            frm = pos
            pos -= size
            span = 'bit="%d"' % frm if size == 1 else 'from="%d" to="%d"' % (frm, pos + 1)
            if kind == 'fx':
                w(level, '<Bits %s fx="1">' % span)
                w(level + 1, '<BitsShortName>FX</BitsShortName>')
                w(level + 1, '<BitsName>Extension indicator</BitsName>')
                w(level + 1, '<BitsValue val="0">End of data item</BitsValue>')
                w(level + 1, '<BitsValue val="1">Extension into next extent</BitsValue>')
                w(level, '</Bits>')
                continue
            if kind == 'spare':
                w(level, '<Bits %s>' % span)
                w(level + 1, '<BitsShortName>spare</BitsShortName>')
                w(level + 1, '<BitsName>Spare bits set to 0</BitsName>')
                w(level + 1, '<BitsConst>0</BitsConst>')
                w(level, '</Bits>')
                continue
            name, title, element, path = payload
            content = context_free(element['rule'], path)
            ct, cc = content['tag'], content['contents']
            encode = ''
            if ct == 'ContentString':
                if cc['tag'] not in STRINGS:
                    raise ConversionError('%s: string type %s is not supported' % (path, cc['tag']))
                encode = STRINGS[cc['tag']]
            elif ct in ('ContentQuantity', 'ContentInteger'):
                if cc['signedness']['tag'] == 'Signed':
                    encode = 'signed'
            elif ct not in ('ContentTable', 'ContentRaw'):
                raise ConversionError('%s: %s is not supported' % (path, ct))
            w(level, '<Bits %s%s>' % (span, ' encode="%s"' % encode if encode else ''))
            w(level + 1, '<BitsShortName>%s</BitsShortName>' % escape(name))
            w(level + 1, '<BitsName>%s</BitsName>' % one_line(title or name))
            if ct == 'ContentTable':
                for val, meaning in cc:
                    w(level + 1, '<BitsValue val="%d">%s</BitsValue>' % (val, one_line(meaning)))
            elif ct == 'ContentQuantity':
                attrs = 'scale="%s"' % decimal_text(number(cc['lsb']))
                for cons in cc['constraints']:
                    limit = decimal_text(number(cons['contents']))
                    if cons['tag'] == 'GreaterThanOrEqualTo':
                        attrs += ' min="%s"' % limit
                    elif cons['tag'] == 'LessThanOrEqualTo':
                        attrs += ' max="%s"' % limit
                    # strict bounds (GreaterThan, LessThan) cannot be written as min/max: left out
                w(level + 1, '<BitsUnit %s>%s</BitsUnit>' % (attrs, escape(UNITS.get(cc['unit'], cc['unit']))))
            w(level, '</Bits>')
        assert pos == 0

    def fixed(self, level, fields, path):
        total = sum(f[0] for f in fields)
        if total % 8:
            raise ConversionError('%s: %d bits, not a whole number of bytes' % (path, total))
        self.w(level, '<Fixed length="%d">' % (total // 8))
        self.bits(level + 1, fields, total)
        self.w(level, '</Fixed>')

    # ---- secondary parts of a compound

    def part(self, level, item, path):
        path = path + '/' + item['name']
        v = context_free(item['rule'], path)
        t, c = v['tag'], v['contents']
        w = self.w
        if t in ('Element', 'Group'):
            self.fixed(level, self.item_fields(item, path.rsplit('/', 1)[0]), path)
        elif t == 'Extended':
            w(level, '<Variable>')
            octets = []
            for m in c:
                octets += self.member_fields(m, path)
                if m is None:
                    self.fixed(level + 1, octets, path)
                    octets = []
            if octets:  # last extent without FX bit
                self.fixed(level + 1, octets, path)
            w(level, '</Variable>')
        elif t == 'Repetitive':
            rt = c['type']
            if rt['tag'] != 'RepetitiveRegular' or rt['contents']['byteSize'] != 1:
                raise ConversionError('%s: repetition %s is not supported (only a 1-byte counter)'
                                      % (path, json.dumps(rt)))
            var = c['variation']
            if var['tag'] == 'Element':
                fields = [(var['contents']['bitSize'], 'element',
                           (item['name'], item.get('title') or '', var['contents'], path))]
            elif var['tag'] == 'Group':
                fields = []
                for m in var['contents']:
                    fields += self.member_fields(m, path)
            else:
                raise ConversionError('%s: repetition of %s is not supported' % (path, var['tag']))
            w(level, '<Repetitive>')
            self.fixed(level + 1, fields, path)
            w(level, '</Repetitive>')
        elif t == 'Compound':
            self.compound(level, c, None, path)
        else:
            raise ConversionError('%s: %s is not supported' % (path, t))

    def compound(self, level, items, fspec_bytes, path):
        """fspec_bytes None: FSPEC extended with FX; N: N bytes, 8 presence bits each, no FX."""
        w = self.w
        per = 8 if fspec_bytes else 7
        nbytes = fspec_bytes or max(1, -(-len(items) // per))
        if len(items) > nbytes * per:
            raise ConversionError('%s: %d items do not fit in %d FSPEC bytes' % (path, len(items), nbytes))
        slots = list(items) + [None] * (nbytes * per - len(items))
        w(level, '<Compound>')
        w(level + 1, '<Variable>')
        presence = 0
        for b in range(nbytes):
            w(level + 2, '<Fixed length="1">')
            for k in range(per):
                it = slots[b * per + k]
                w(level + 3, '<Bits bit="%d">' % (8 - k))
                if it is None:
                    w(level + 4, '<BitsShortName>spare</BitsShortName>')
                    w(level + 4, '<BitsName>Spare bit set to 0</BitsName>')
                    w(level + 4, '<BitsConst>0</BitsConst>')
                else:
                    presence += 1
                    w(level + 4, '<BitsShortName>%s</BitsShortName>' % escape(it['name']))
                    w(level + 4, '<BitsName>%s</BitsName>' % one_line(it.get('title') or it['name']))
                    w(level + 4, '<BitsPresence>%d</BitsPresence>' % presence)
                w(level + 3, '</Bits>')
            if not fspec_bytes:
                w(level + 3, '<Bits bit="1" fx="1">')
                w(level + 4, '<BitsShortName>FX</BitsShortName>')
                w(level + 4, '<BitsName>Extension indicator</BitsName>')
                w(level + 4, '<BitsValue val="0">no extension</BitsValue>')
                w(level + 4, '<BitsValue val="1">extension</BitsValue>')
                w(level + 3, '</Bits>')
            w(level + 2, '</Fixed>')
        w(level + 1, '</Variable>')
        for it in items:
            if it is not None:
                self.part(level + 1, it, path)
        w(level, '</Compound>')

    # ---- the whole RE item

    def data_item(self):
        c, w = self.root, self.w
        ed, dt = c['edition'], c['date']
        cat = c['category']
        w(1, '<!--')
        w(2, 'Reserved Expansion Field, %s' % one_line(c['title']))
        w(2, 'Edition %d.%d (%04d-%02d-%02d). Generated from the asterix-specs JSON definition'
          % (ed['major'], ed['minor'], dt['year'], dt['month'], dt['day']))
        w(2, '(%s) by asterix-specs-converter/asterixexpansion2xml.py: do not edit by hand.' % self.source)
        w(1, '-->')
        w(1, '<DataItem id="RE">')
        w(2, '<DataItemName>Reserved Expansion Field</DataItemName>')
        w(2, '<DataItemDefinition>Reserved Expansion Field of ASTERIX Cat %03d, %s, edition %d.%d</DataItemDefinition>'
          % (cat, one_line(c['title']), ed['major'], ed['minor']))
        w(2, '<DataItemFormat desc="One byte length field, followed by the items indicator and the encoded items.">')
        w(3, '<Explicit>')
        self.compound(4, c['items'], c.get('fspecByteSize'), 'CAT%03d/RE' % cat)
        w(3, '</Explicit>')
        w(2, '</DataItemFormat>')
        w(2, '<DataItemNote/>')
        w(1, '</DataItem>')
        return self.w.text()


# <DataItem id="RE"> ... </DataItem>, with the comment right before it (only blanks in between)
RE_ITEM = re.compile(r'(?:[ \t]*<!--(?:(?!-->).)*-->[ \t]*\n(?:[ \t]*\n)*)?'
                     r'[ \t]*<DataItem\s+id="RE"\s*>.*?</DataItem>[ \t]*\n', re.S)
UAP = re.compile(r'^[ \t]*<UAP[\s>]', re.M)


def splice(base, item, category):
    m = re.search(r'<Category\s+id="(\d+)"', base)
    if not m or int(m.group(1)) != category:
        raise ConversionError('the base file is not a CAT%03d definition' % category)
    found = list(RE_ITEM.finditer(base))
    if len(found) > 1:
        raise ConversionError('the base file has %d RE DataItems' % len(found))
    if found:
        return base[:found[0].start()] + item + base[found[0].end():]
    u = UAP.search(base)
    if not u:
        raise ConversionError('the base file has no RE DataItem and no <UAP>')
    if not re.search(r'<UAPItem[^>]*>\s*RE\s*</UAPItem>', base):
        sys.stderr.write('warning: the UAP of the base file has no RE item, the RE DataItem will never be decoded\n')
    return base[:u.start()] + item + '\n' + base[u.start():]


def main():
    ap = argparse.ArgumentParser(description='Convert an asterix-specs Reserved Expansion Field JSON '
                                             'definition into the RE DataItem of an asterix XML definition.')
    ap.add_argument('json', help='asterix-specs JSON of the expansion ("tag": "AsterixExpansion")')
    ap.add_argument('--base', help='XML definition of the category: output is a copy of it with the RE DataItem '
                                   'replaced (or added before the UAP)')
    ap.add_argument('-o', '--outfile', help='write here instead of standard output')
    args = ap.parse_args()

    try:
        with open(args.json, encoding='utf-8') as f:
            root = json.load(f)
        conv = Converter(root, os.path.basename(args.json))
        result = conv.data_item()
        if args.base:
            with open(args.base, encoding='utf-8', newline='') as f:
                result = splice(f.read(), result, conv.root['category'])
    except ConversionError as e:
        sys.stderr.write('error: %s\n' % e)
        return 1
    if args.outfile:
        with open(args.outfile, 'w', encoding='utf-8', newline='') as f:
            f.write(result)
    else:
        sys.stdout.write(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
