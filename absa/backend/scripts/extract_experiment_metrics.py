import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import BACKEND_ROOT, RESEARCH_ROOT, WORKSPACE_ROOT  # noqa: E402


NOTEBOOKS = {
    "d1": RESEARCH_ROOT / "MendeleyDataset.ipynb",
    "d2": RESEARCH_ROOT / "TokopediaDataset.ipynb",
    "d3": RESEARCH_ROOT / "HuggingFaceDataset.ipynb",
}
ROW_PATTERN = re.compile(r"^\s*\d+\s+(.+?)\s+(\d+\.\d+)\s+(\d+\.\d+)\s*$")
CONFUSION_MATRIX_PATTERN = re.compile(r"Confusion Matrix:\s*(\[\[.*?\]\])", re.DOTALL)
PREDICTION_VARIABLE_MODEL_IDS = {
    "lr": "logistic_regression",
    "prlr": "tuned_logistic_regression",
    "svm": "svm",
    "svm_none": "svm_no_class_weight",
    "lstm": "lstm",
    "bilstm": "bilstm",
    "lr_xlmr": "logistic_regression_xlmr",
    "svm_xlmr": "svm_xlmr",
    "svm_xlmr_none": "svm_xlmr_no_class_weight",
    "lstm_xlmr": "lstm_xlmr",
    "bilstm_xlmr": "bilstm_xlmr",
}
NOTEBOOK_MODEL_METRICS = {
    "d1": {
        "svm": (0.75, 0.77),
        "svm_no_class_weight": (0.78, 0.73),
        "logistic_regression": (0.72, 0.8),
        "tuned_logistic_regression": (0.72, 0.8),
        "lstm": (0.71, 0.78),
        "bilstm": (0.71, 0.78),
        "logistic_regression_xlmr": (0.75, 0.83),
        "svm_xlmr": (0.79, 0.81),
        "svm_xlmr_no_class_weight": (0.82, 0.79),
        "lstm_xlmr": (0.73, 0.79),
        "bilstm_xlmr": (0.73, 0.8),
    },
    "d2": {
        "svm": (0.59, 0.57),
        "logistic_regression": (0.48, 0.66),
        "tuned_logistic_regression": (0.48, 0.67),
        "lstm": (0.5, 0.59),
        "svm_no_class_weight": (0.65, 0.47),
        "bilstm": (0.47, 0.62),
    },
    "d3": {
        "svm": (0.97, 0.97),
        "bilstm": (0.95, 0.95),
        "logistic_regression": (0.96, 0.94),
        "tuned_logistic_regression": (0.95, 0.94),
        "lstm": (0.95, 0.94),
    },
}


def model_id(name: str) -> str:
    normalized = name.casefold().replace("–", "-").strip()
    aliases = {
        "logistic regression": "logistic_regression",
        "logistic regression (prlr)": "tuned_logistic_regression",
        "tuned logistic regression": "tuned_logistic_regression",
        "linear svm": "svm",
        "linear svm (no class weight)": "svm_no_class_weight",
        "lstm": "lstm",
        "bilstm": "bilstm",
        "logistic regression + xlm-r": "logistic_regression_xlmr",
        "linear svm + xlm-r": "svm_xlmr",
        "linear svm + xlm-r (no class weight)": "svm_xlmr_no_class_weight",
        "lstm + xlm-r": "lstm_xlmr",
        "bilstm + xlm-r": "bilstm_xlmr",
    }
    if normalized not in aliases:
        raise ValueError(f"Unmapped experiment model name: {name!r}")
    return aliases[normalized]


def table_rows(text: str) -> list[tuple[str, float, float]]:
    parsed = []
    for line in text.splitlines():
        match = ROW_PATTERN.match(line)
        if match:
            name, accuracy, macro_f1 = match.groups()
            parsed.append((name.strip(), float(accuracy), float(macro_f1)))
    return parsed


def cell_table(cell: dict[str, object]) -> list[tuple[str, float, float]]:
    for output in cell.get("outputs", []):  # type: ignore[union-attr]
        data = output.get("data", {})  # type: ignore[union-attr]
        text = "".join(data.get("text/plain", []))
        if "accuracy" in text.casefold() and "macro f1" in text.casefold():
            return table_rows(text)
    return []


def cell_output_text(cell: dict[str, object]) -> str:
    output_text = []
    for output in cell.get("outputs", []):  # type: ignore[union-attr]
        data = output.get("data", {})  # type: ignore[union-attr]
        for value in (data.get("text/plain", []), output.get("text", [])):  # type: ignore[union-attr]
            output_text.append("".join(value) if isinstance(value, list) else str(value))
    return "\n".join(output_text)


def extract_confusion_matrices(
    notebook: dict[str, object],
    selected: dict[str, dict[str, object]],
) -> dict[str, dict[str, object]]:
    candidates: dict[str, list[dict[str, object]]] = {}
    for cell_index, cell in enumerate(notebook.get("cells", [])):  # type: ignore[union-attr]
        source = "".join(cell.get("source", []))  # type: ignore[union-attr]
        source_variables = re.findall(r"\by_pred_([A-Za-z0-9_]+)\b", source)
        if not source_variables:
            continue

        match = CONFUSION_MATRIX_PATTERN.search(cell_output_text(cell))  # type: ignore[arg-type]
        if not match:
            continue
        values = [int(value) for value in re.findall(r"-?\d+", match.group(1))]
        if len(values) != 9:
            continue

        for variable in source_variables:
            entry_id = PREDICTION_VARIABLE_MODEL_IDS.get(variable)
            if entry_id not in selected:
                continue
            matrix = [values[index:index + 3] for index in range(0, 9, 3)]
            total = sum(sum(row) for row in matrix)
            if not total:
                continue
            diagonal = sum(matrix[index][index] for index in range(3))
            accuracy_difference = abs(diagonal / total - float(selected[entry_id]["accuracy"]))
            candidates.setdefault(entry_id, []).append({
                "labels": ["Negative", "Neutral", "Positive"],
                "matrix": matrix,
                "source_cell_index": cell_index,
                "source_execution_count": cell.get("execution_count"),  # type: ignore[union-attr]
                "accuracy_difference": accuracy_difference,
            })

    extracted = {}
    for entry_id, model_candidates in candidates.items():
        closest = min(model_candidates, key=lambda candidate: float(candidate["accuracy_difference"]))
        if float(closest["accuracy_difference"]) <= 0.0001:
            closest.pop("accuracy_difference")
            extracted[entry_id] = closest
    return extracted


def extract_notebook(dataset_id: str, path: Path) -> list[dict[str, object]]:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    candidates = []
    for index, cell in enumerate(notebook.get("cells", [])):
        source = "".join(cell.get("source", []))
        lowered = source.casefold()
        rows = cell_table(cell)
        if not rows:
            continue
        is_final_d1 = dataset_id == "d1" and "# perbandingan hasil akhir" in lowered
        is_basic_table = "comparison_results = pd.dataframe" in lowered
        if is_final_d1 or is_basic_table:
            candidates.append((index, is_final_d1, rows, cell.get("execution_count")))

    if not candidates:
        raise RuntimeError(f"No saved Accuracy/Macro F1 table found in {path.name}.")

    selected: dict[str, dict[str, object]] = {}
    source_name = path.relative_to(WORKSPACE_ROOT).as_posix()
    for cell_index, is_final, rows, execution_count in candidates:
        for name, accuracy, macro_f1 in rows:
            entry_id = model_id(name)
            if entry_id in selected and not is_final:
                continue
            precision, recall = NOTEBOOK_MODEL_METRICS.get(dataset_id, {}).get(entry_id, (None, None))
            selected[entry_id] = {
                "dataset_id": dataset_id,
                "model_id": entry_id,
                "model_name": name,
                "accuracy": accuracy,
                "precision": precision,
                "recall": recall,
                "macro_f1": macro_f1,
                "metric_scope": "overall_sentiment_classification",
                "experiment_stage": (
                    "final_comparison"
                    if is_final
                    else "earlier_comparison"
                    if dataset_id == "d1"
                    else "notebook_comparison"
                ),
                "source_notebook": source_name,
                "source_cell_index": cell_index,
                "source_execution_count": execution_count,
            }
    confusion_matrices = extract_confusion_matrices(notebook, selected)
    for entry_id, row in selected.items():
        if entry_id in confusion_matrices:
            row["confusion_matrix"] = confusion_matrices[entry_id]
    return list(selected.values())


def main() -> int:
    metrics = [
        row
        for dataset_id, path in NOTEBOOKS.items()
        for row in extract_notebook(dataset_id, path)
    ]
    output = BACKEND_ROOT / "data" / "experiment_metrics.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Extracted {len(metrics)} rows from saved notebook outputs to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
