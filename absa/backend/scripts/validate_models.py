import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.sentiment_engine import ModelError, sentiment_engine  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect local SENTIMIND model artifacts.")
    parser.add_argument("--dataset", choices=("d1", "d2", "d3"))
    parser.add_argument(
        "--load", nargs=2, metavar=("DATASET", "MODEL_ID"),
        help="Load one model and make a smoke prediction using a neutral example.",
    )
    args = parser.parse_args()
    models = sentiment_engine.list_models(args.dataset)
    if args.load:
        dataset_id, model_id = args.load
        try:
            prediction = sentiment_engine.predict(
                dataset_id, model_id, "Barang sudah diterima."
            )
            for item in models:
                if item["dataset_id"] == dataset_id and item["id"] == model_id:
                    item["smoke_test"] = prediction
                    item["status"] = "usable"
        except ModelError as error:
            for item in models:
                if item["dataset_id"] == dataset_id and item["id"] == model_id:
                    item["status"] = "unavailable"
                    item["reason"] = str(error)
    print(json.dumps(models, ensure_ascii=False, indent=2))
    return 0 if all(item["status"] != "unavailable" for item in models) else 1


if __name__ == "__main__":
    raise SystemExit(main())
