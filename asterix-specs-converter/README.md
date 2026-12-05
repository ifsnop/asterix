# Asterix specifications

[eurocontrol]: http://www.eurocontrol.int/services/asterix
[converter]: https://zoranbosnjak.github.io/asterix-specs/bin/converter-static
[asterix-specs]: https://github.com/zoranbosnjak/asterix-specs
[asterix-specs-out]: https://zoranbosnjak.github.io/asterix-specs/
[syntax]: https://zoranbosnjak.github.io/asterix-specs/syntax.html

This project uses `.xml` files for asterix definitions. The `.xml` files
can be created and maintained by editing the files directly, however a
prefered approach is to *convert* existing definition files instead.

Basic conversion flow:

`(unstructured).pdf` &rarr; `.ast` &harr; `.json` &rarr; `.xml`

This directory contains a script to convert asterix definitions
from `.json` to `.xml` format.

## Asterix specification formats

* Original asterix definitions are defined as unstructured (free text)
`.pdf` files by [eurocontrol][eurocontrol].

* A [structured version][asterix-specs-out] of the specifications is available
in `.ast` and `.json` formats. Custom `.ast` format uses a [low overhead
syntax][syntax] and is used to maintain the specifications.
A [converter][converter] exists, as part of
[asterix-specs project][asterix-specs], to convert between
`.ast` and `.json` syntaxes in both directions transparently.

* `.json` files are in turn converted to the target `.xml` format,
using a script from this directory.

In case of problems in asterix definitions, users of this project are
encouraged to report problems upstream.

## Running `asterixjson2xml.py` script

> **_NOTE:_** `asterixjson2xml.py` script requires `python36` or higher.

### Basic conversion example:

```bash
# check python version
python3 --version

# download definition in .json format
curl https://zoranbosnjak.github.io/asterix-specs/specs/cat062/cats/cat1.18/definition.json > input.json

# convert json to xml
python3 asterixjson2xml.py < input.json > output.xml

# or directly
curl https://zoranbosnjak.github.io/asterix-specs/specs/cat062/cats/cat1.18/definition.json | python3 asterixjson2xml.py
```

### Combine CAT+REF definition to a single xml:

```bash
python3 asterixjson2xml.py --cat category.json --ref ref.json --outfile out.xml
```
## Running `update-specs.py` script
This scripts autimatically reads latest Asterix specifications from
[asterix-specs-out] and creates all XML definitions in specs folder.

```bash
python3 update-specs.py
```

## Reserved Expansion Fields: `asterixexpansion2xml.py`

`asterixjson2xml.py` reads the *old* asterix-specs JSON format (`"type"`,
`"catalogue"`, ...) and does not render the `--ref` input. Reserved Expansion
Field (RE) definitions in the *current* asterix-specs JSON format
(`{"tag": "AsterixExpansion", "contents": {...}}`, `"tag"`/`"contents"` all the
way down) are converted with `asterixexpansion2xml.py` instead. It writes the
`<DataItem id="RE">` of a category definition; the other items and the UAP come
from an existing `.xml` file. Python 3.6 or later, standard library only.

```bash
# print the RE DataItem only
python3 asterixexpansion2xml.py expansions/REF.json

# new definition: copy of the category file with its RE DataItem (and the comment
# right before it) replaced; if the file has no RE DataItem it is added before <UAP>
python3 asterixexpansion2xml.py expansions/REF.json \
    --base ../install/config/asterix_catNNN_X_Y.xml \
    -o ../install/config/asterix_catNNN_X_Y_RE_A_B.xml
```

Everything outside the RE DataItem is copied byte for byte, and running the
script again with `--base` on its own output gives the same file.

### Adding or updating an expansion

1. Put the JSON in `expansions/` (keep the name it was published with, it is
   written in the comment of the generated item).
2. Generate the definition with `--base` (new file name `..._RE_<major>_<minor>.xml`
   is the convention), then add a line to the header comment of the new file
   (`Modified:` date, author, what changed). Do not edit the generated RE item by
   hand: change the JSON or the script and regenerate.
3. Add the pair to `expansions/generated.txt` (`JSON|XML`). `tests/run_tests.sh`
   (section `specs`, run in CI) regenerates every listed file and fails if the
   RE item differs, and if the copy in `asterix/config` (Python package) differs
   from the one in `install/config`.
4. If the new file replaces the default definition of the category, change it
   in `install/config/asterix.ini`, replace the copy in `asterix/config`, and
   regenerate `install/sample_output/filter.txt` and the golden outputs (see
   `tests/README.md`, "Definitions change").
5. Check it with real data: `asterix -d <ini> -f <file> -j` and `-je`, and a
   record with every subitem present if you can build one.

Example (CAT048, Appendix A edition 1.13):

```bash
python3 asterixexpansion2xml.py expansions/asterixcat048_annexA_v1.13_definition.json \
    --base ../install/config/asterix_cat048_1_21.xml \
    -o ../install/config/asterix_cat048_1_21_RE_1_13.xml
```

### JSON to XML mapping

| asterix-specs JSON | XML |
|---|---|
| expansion items (`fspecByteSize` N) | `<Explicit><Compound>`, FSPEC of N bytes with 8 presence bits each and **no FX** |
| `Compound` inside an item | nested `<Compound>`, FSPEC of 7 presence bits + FX per byte |
| `Element`, `Group` | `<Fixed>` with one `<Bits>` per element, positions from the bit sizes |
| `Spare` | `spare` bits with `<BitsConst>0</BitsConst>` |
| `Extended` | `<Variable>`, one `<Fixed>` per extent, FX bit `fx="1"` |
| `Repetitive` with a 1-byte counter (`RepetitiveRegular`, `byteSize` 1) | `<Repetitive><Fixed>` |
| `ContentTable` | `<BitsValue val="n">` |
| `ContentQuantity` | `<BitsUnit scale="lsb" min max>unit</BitsUnit>` (lsb and `>=`/`<=` constraints as exact decimals; `encode="signed"` if signed; units `°` `m²` `dBm²` as `deg` `m2` `dBm2`) |
| `ContentInteger` | plain bits (`encode="signed"` if signed) |
| `ContentString` `StringOctal` / `StringAscii` / `StringICAO` | `encode="octal"` / `"ascii"` / `"6bitschar"` |
| `ContentRaw` | plain bits |

Item titles become `BitsName` (the first line of the description when there is
no title, the short name otherwise). Not supported, the script stops with an
error that names the item: `Dependent` rules, `Explicit` and `Bds` inside the
expansion, `RepetitiveFx` and counters other than 1 byte, and full category
definitions (`AsterixBasic`).

## Conversion workflow when .json file is available

- download `.json` file;
- convert `.json` to `.xml`;
- review generated `.xml` file;
- compare new `.xml` file with an old one (if exists);
- commit new/changed `.xml` file to this repository;

> **_NOTE:_** If the resulting `.xml` file in not as expected, check/modify
the `asterixjson2xml.py` script.

> **_NOTE:_** Do not manually edit converted `.xml` files if possible.

## Updating asterix specifications

Asterix specifications shall be extended/modified in the upstream
[asterix-specs project][asterix-specs].

Procedure:

- clone [asterix-specs project][asterix-specs];
- add/modify `.ast` file(s);
- validate file(s) using a [converter][converter];
- the same converter can be used to convert to `.json` for local testing;
- pretify modified `.ast` files, using a converter.
- review changes by peer reviewer, make sure that changes are correct and complete;
- create pull request to make the changes available to others;

