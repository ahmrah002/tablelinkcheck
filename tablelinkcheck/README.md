# TableLinkCheck (working name)

A lightweight Python library and command-line tool for checking **relationships between CSV datasets**, rather than just checking individual files. No external runtime dependencies, online account, API key, or data uploads.

## Example

A study has a participants table and a visits table. Every visit must reference an existing participant. A duplicate participant ID, invalid date, out-of-range age, or orphan visit can corrupt an analysis if left unnoticed.

## Try it on macOS or Linux

Extract this ZIP, then in Terminal run (adjust the directory if needed):

```sh
cd ~/Downloads/tablelinkcheck
python3 -m tablelinkcheck examples/contract.json
```

Requires Python 3.10+. The included example is intentionally invalid: the report identifies four issues across seven fictional rows. Exit code 1 is expected. No pip installation is needed to try the source.

For local installation, if desired:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
tablelinkcheck examples/contract.json
```

## Use with your own files

Copy `examples/contract.json`, adapt its table names, relative CSV paths, and column rules. Run:

```sh
python3 -m tablelinkcheck path/to/contract.json
```

Files are resolved relative to the contract directory by default. Add `--root path/to/data` to change that. The contract requires a `tables` object. Each table has a `file`, a `columns` object, and an optional ordered `primary_key` array. Each column accepts a `type` (text, integer, number, ISO date, or boolean), optional `required`, numeric `min` and `max`, and an exact-string `choices` array. Optional foreign keys reference complete target primary keys, in order, including composite keys.

Nonempty cell values are trimmed. Primary and foreign keys are compared as text: 001 and 1 are different. A blank foreign key is allowed unless its columns are required; a partially blank composite key is flagged. All contract columns must appear in the CSV header; extra columns also produce findings. Missing/bad files block affected foreign-key checks rather than generating misleading orphan errors.

### Python API

```python
from tablelinkcheck import validate

report = validate("examples/contract.json")
for issue in report["issues"]:
    print(issue["table"], issue["row"], issue["code"])
```

Exit codes: 0 valid; 1 data issues; 2 invalid contract.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Privacy and limitations

Files are read locally; reports omit raw cell values but include table/column names and record numbers. Review reports before sharing. Logical record indexes are used, not physical line numbers for multiline CSV records. The first release keeps rows and key indexes in memory. It handles UTF-8 CSV with comma delimiters and does not support Excel, automatic schema inference, arbitrary SQL checks, or arbitrary date formats. Validation reflects the specified contract, not scientific or clinical correctness. Only use anonymized or otherwise authorized research data.

## Project status

Initial prototype, not yet published or independently adopted. The name and proposed MIT license must be confirmed before public release. No usage, package dependency or contributor metrics are claimed. Existing validators include Pandera and Frictionless; the focus here is a small, standard-library-only tool for explicit cross-table checks and value-free reports. See ROADMAP.md.
