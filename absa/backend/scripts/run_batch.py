import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.batch_service import run_batch  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SENTIMIND batch sentiment and aspect analysis.")
    parser.add_argument("--dataset", choices=("d1", "d2", "d3"), required=True)
    parser.add_argument(
        "--method", choices=("lexicon_baseline", "model_based"), default="lexicon_baseline"
    )
    parser.add_argument("--model", dest="model_id")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        result = run_batch(args.dataset, args.method, args.model_id)
    except (ValueError, OSError) as error:
        parser.exit(2, f"Batch failed: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

