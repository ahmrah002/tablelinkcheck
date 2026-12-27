import argparse
import json
import sys
from .core import validate, ContractError


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check relational integrity of local CSV tables")
    parser.add_argument("contract", help="JSON contract file")
    parser.add_argument("--root", help="CSV directory (defaults to contract directory)")
    args = parser.parse_args(argv)
    try:
        report = validate(args.contract, args.root)
    except ContractError as exc:
        print(f"Contract error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
