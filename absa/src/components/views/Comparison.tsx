import { Fragment, useEffect, useMemo, useState } from 'react';
import { ArrowLeft, ChevronRight, GitCompare } from 'lucide-react';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { api, type ExperimentMetric } from '@/lib/api';
import type { ViewId } from '@/App';

interface ComparisonProps {
  onNavigate: (view: ViewId) => void;
}

const DATASET_IDS = ['d1', 'd2', 'd3'] as const;
type DatasetId = (typeof DATASET_IDS)[number];
const DATASET_NAME_MAP: Record<DatasetId, string> = { d1: 'D1 · Mendeley', d2: 'D2 · Kaggle', d3: 'D3 · Hugging Face' };
const DATASET_COLORS: Record<DatasetId, string> = { d1: '#2563eb', d2: '#10b981', d3: '#f59e0b' };
const METRIC_OPTIONS = [
  { key: 'accuracy', label: 'Accuracy' },
  { key: 'precision', label: 'Precision' },
  { key: 'recall', label: 'Recall' },
  { key: 'macro_f1', label: 'Macro F1-score' },
] as const;
type MetricKey = (typeof METRIC_OPTIONS)[number]['key'];
const MODEL_ORDER = [
  'logistic_regression',
  'svm',
  'tuned_logistic_regression',
  'svm_no_class_weight',
  'lstm',
  'bilstm',
  'logistic_regression_xlmr',
  'svm_xlmr',
  'svm_xlmr_no_class_weight',
  'lstm_xlmr',
  'bilstm_xlmr',
];

function modelDisplayName(result: ExperimentMetric): string {
  return result.model_id === 'tuned_logistic_regression' &&
    result.model_name === 'Logistic Regression (PRLR)'
    ? 'Tuned Logistic Regression (PRLR)'
    : result.model_name;
}

function chartModelName(result: ExperimentMetric): string {
  const shortNames: Record<string, string> = {
    logistic_regression: 'LR',
    svm: 'Linear SVM',
    tuned_logistic_regression: 'LR (PRLR)',
    svm_no_class_weight: 'Linear SVM (No Class Weight)',
    lstm: 'LSTM',
    bilstm: 'BiLSTM',
    logistic_regression_xlmr: 'LR + XLM-R',
    svm_xlmr: 'Linear SVM + XLM-R',
    svm_xlmr_no_class_weight: 'Linear SVM + XLM-R (No Class Weight)',
    lstm_xlmr: 'LSTM + XLM-R',
    bilstm_xlmr: 'BiLSTM + XLM-R',
  };
  return shortNames[result.model_id] ?? modelDisplayName(result);
}

function formatMetricValue(value?: number | null) {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return 'Tidak tersedia';
  }
  return `${(value * 100).toFixed(2)}%`;
}

export function Comparison({ onNavigate }: ComparisonProps) {
  const [results, setResults] = useState<ExperimentMetric[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [visibleMetrics, setVisibleMetrics] = useState<Record<MetricKey, boolean>>({
    accuracy: true,
    precision: true,
    recall: true,
    macro_f1: true,
  });
  const [visibleDatasets, setVisibleDatasets] = useState<Record<DatasetId, boolean>>({ d1: true, d2: true, d3: true });
  const [visibleModels, setVisibleModels] = useState<string[]>([]);
  const [expandedMatrices, setExpandedMatrices] = useState<Record<string, boolean>>({});

  useEffect(() => {
    let active = true;
    api.experiments()
      .then(experimentData => {
        if (active) {
          setResults(experimentData.results);
          setVisibleModels([...new Set(experimentData.results.map(result => result.model_id))]);
        }
      })
      .catch(cause => { if (active) setError(cause instanceof Error ? cause.message : 'Gagal memuat data model.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const activeMetricOptions = METRIC_OPTIONS.filter(option => visibleMetrics[option.key]);
  const availableModelResults = useMemo(() => {
    const modelResults = new Map<string, ExperimentMetric>();
    for (const result of results) {
      const datasetId = result.dataset_id as DatasetId;
      if (visibleDatasets[datasetId] && !modelResults.has(result.model_id)) {
        modelResults.set(result.model_id, result);
      }
    }
    return [...modelResults.values()].sort((left, right) => {
      const leftOrder = MODEL_ORDER.indexOf(left.model_id);
      const rightOrder = MODEL_ORDER.indexOf(right.model_id);
      return (leftOrder < 0 ? MODEL_ORDER.length : leftOrder) - (rightOrder < 0 ? MODEL_ORDER.length : rightOrder)
        || left.model_id.localeCompare(right.model_id);
    });
  }, [results, visibleDatasets]);
  const filteredResults = useMemo(
    () => results.filter(result =>
      visibleDatasets[result.dataset_id as DatasetId] && visibleModels.includes(result.model_id),
    ),
    [results, visibleDatasets, visibleModels],
  );
  const chartBars = useMemo(() => {
    return visibleModels.filter(modelId => availableModelResults.some(result => result.model_id === modelId))
      .flatMap(modelId => activeMetricOptions.flatMap(metric => (
      DATASET_IDS.flatMap(datasetId => {
        if (!visibleDatasets[datasetId]) return [];
        const result = results.find(item => item.model_id === modelId && item.dataset_id === datasetId);
        if (!result) return [];
        const value = result[metric.key];
        return [{
          datasetId,
          metric,
          result,
          value: typeof value === 'number' && Number.isFinite(value) ? value : null,
        }];
      })
    )));
  }, [activeMetricOptions, availableModelResults, results, visibleDatasets, visibleModels]);

  return (
    <div className="space-y-6 animate-fade-in">
      <button onClick={() => onNavigate('dashboard')} className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700"><ArrowLeft size={14} /> Kembali ke Research Dashboard</button>
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-600"><GitCompare size={20} /></div>
        <div><h1 className="text-2xl font-bold text-slate-800">Model Comparison</h1><p className="mt-0.5 text-sm text-slate-500">Perbandingan hasil eksperimen setiap model pada dataset asalnya.</p></div>
      </div>
      {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
      {loading && <p className="text-sm text-slate-500">Memuat metrik eksperimen…</p>}
      {!loading && results.length === 0 && !error && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">Belum ada tabel metrik eksperimen yang dapat dibaca.</p>}

      {!loading && results.length > 0 && (
        <Card>
          <CardHeader title="Grafik Perbandingan Model" subtitle="Hasil mengikuti filter model, dataset, dan metrik yang aktif; nilai antar-dataset tidak dirata-ratakan." />
          <CardBody>
            <section aria-label="Pengaturan grafik" className="space-y-5">
              <fieldset>
                <legend className="mb-2 text-xs font-semibold text-slate-700">Metrik yang ditampilkan</legend>
                <div className="flex flex-wrap gap-2">
                  {METRIC_OPTIONS.map(option => (
                    <label
                      key={option.key}
                      className={`inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition ${visibleMetrics[option.key] ? 'border-slate-300 bg-slate-50 text-slate-700' : 'border-slate-200 bg-white text-slate-400'}`}
                    >
                      <input
                        type="checkbox"
                        checked={visibleMetrics[option.key]}
                        onChange={() => setVisibleMetrics(current => ({ ...current, [option.key]: !current[option.key] }))}
                        className="h-3.5 w-3.5 rounded border-slate-300"
                      />
                      {option.label}
                    </label>
                  ))}
                </div>
              </fieldset>

              <fieldset>
                <legend className="mb-2 text-xs font-semibold text-slate-700">Dataset yang ditampilkan</legend>
                <div className="flex flex-wrap gap-2">
                  {DATASET_IDS.map(datasetId => (
                    <label
                      key={datasetId}
                      className={`inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition ${visibleDatasets[datasetId] ? 'border-slate-300 bg-slate-50 text-slate-700' : 'border-slate-200 bg-white text-slate-400'}`}
                    >
                      <input
                        type="checkbox"
                        checked={visibleDatasets[datasetId]}
                        onChange={() => setVisibleDatasets(current => ({ ...current, [datasetId]: !current[datasetId] }))}
                        className="h-3.5 w-3.5 rounded border-slate-300"
                      />
                      <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: DATASET_COLORS[datasetId] }} />
                      {DATASET_NAME_MAP[datasetId]}
                    </label>
                  ))}
                </div>
              </fieldset>

              <fieldset>
                <legend className="mb-2 text-xs font-semibold text-slate-700">Model yang ditampilkan</legend>
                <div className="mb-2 flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setVisibleModels(availableModelResults.map(result => result.model_id))}
                    className="text-xs font-medium text-blue-700 hover:text-blue-800"
                  >
                    Pilih semua
                  </button>
                  <button
                    type="button"
                    onClick={() => setVisibleModels([])}
                    className="text-xs font-medium text-slate-500 hover:text-slate-700"
                  >
                    Hapus pilihan
                  </button>
                </div>
                {availableModelResults.length ? (
                  <div className="flex flex-wrap gap-2">
                    {availableModelResults.map(result => (
                      <label
                        key={result.model_id}
                        className={`inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition ${visibleModels.includes(result.model_id) ? 'border-slate-300 bg-slate-50 text-slate-700' : 'border-slate-200 bg-white text-slate-400'}`}
                      >
                        <input
                          type="checkbox"
                          checked={visibleModels.includes(result.model_id)}
                          onChange={() => setVisibleModels(current => current.includes(result.model_id)
                            ? current.filter(modelId => modelId !== result.model_id)
                            : [...current, result.model_id])}
                          className="h-3.5 w-3.5 rounded border-slate-300"
                        />
                        {modelDisplayName(result)}
                      </label>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">Tidak ada model dengan hasil eksperimen pada dataset yang dipilih.</p>
                )}
              </fieldset>
            </section>

            <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 border-y border-slate-100 py-3" aria-label="Legenda dataset">
              {DATASET_IDS.filter(datasetId => visibleDatasets[datasetId]).map(datasetId => (
                <span key={datasetId} className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: DATASET_COLORS[datasetId] }} />
                  {DATASET_NAME_MAP[datasetId]}
                </span>
              ))}
            </div>

            {chartBars.length ? (
              <>
                <div className="mt-3 grid grid-cols-[minmax(0,1fr)_3.25rem] items-end gap-1 text-[10px] text-slate-400 sm:grid-cols-[12rem_minmax(0,1fr)_3.5rem] sm:gap-2">
                  <span className="hidden sm:block" />
                  <div className="flex justify-between px-1"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>
                  <span />
                </div>
                <div className="mt-2 max-h-[720px] overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-2 sm:p-3" aria-label="Grafik batang horizontal semua kombinasi model, metrik, dataset">
                  {chartBars.map((bar, index) => {
                    const { result, datasetId, metric, value } = bar;
                    const tooltip = `${modelDisplayName(result)} · ${DATASET_NAME_MAP[datasetId]} · ${metric.label}: ${formatMetricValue(value)}`;
                    const valuePercent = typeof value === 'number' ? Math.max(0, Math.min(100, value * 100)) : 0;
                    const startsModel = index === 0 || chartBars[index - 1].result.model_id !== result.model_id;
                    return (
                      <div
                        key={`${result.model_id}-${metric.key}-${datasetId}`}
                        className={`grid gap-1 py-1.5 sm:grid-cols-[12rem_minmax(0,1fr)_3.5rem] sm:items-center sm:gap-2 ${startsModel ? 'border-t border-slate-300 pt-3' : 'border-b border-slate-100'}`}
                      >
                        <span className="truncate text-xs font-medium text-slate-700" title={tooltip}>
                          {chartModelName(result)} · {datasetId.toUpperCase()} · {metric.label}
                        </span>
                        {typeof value === 'number' ? (
                          <button
                            type="button"
                            title={tooltip}
                            aria-label={tooltip}
                            className="relative h-5 w-full overflow-hidden rounded bg-white text-left focus:outline-none focus:ring-2 focus:ring-blue-400"
                          >
                            <span className="absolute inset-y-0 left-0 rounded" style={{ width: `${valuePercent}%`, backgroundColor: DATASET_COLORS[datasetId] }} />
                            <span className="sr-only">{tooltip}</span>
                          </button>
                        ) : (
                          <div className="flex h-5 items-center rounded bg-white px-2 text-[10px] text-slate-400">Tidak tersedia</div>
                        )}
                        <span className="text-right text-xs tabular-nums text-slate-700" title={formatMetricValue(value)}>{formatMetricValue(value)}</span>
                      </div>
                    );
                  })}
                </div>
              </>
            ) : (
              <p className="mt-4 rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
                {!DATASET_IDS.some(datasetId => visibleDatasets[datasetId])
                  ? 'Pilih setidaknya satu dataset untuk menampilkan hasilnya.'
                  : !visibleModels.some(modelId => availableModelResults.some(result => result.model_id === modelId))
                    ? 'Pilih setidaknya satu model untuk menampilkan hasilnya.'
                    : 'Pilih setidaknya satu metrik untuk menampilkan grafik.'}
              </p>
            )}

          </CardBody>
        </Card>
      )}

      {DATASET_IDS.filter(datasetId => visibleDatasets[datasetId]).map(datasetId => {
        const datasetResults = filteredResults.filter(result => result.dataset_id === datasetId)
          .sort((left, right) => (right.macro_f1 ?? 0) - (left.macro_f1 ?? 0));
        return (
          <Card key={datasetId}>
            <CardHeader title={DATASET_NAME_MAP[datasetId]} />
            <CardBody>
              {datasetResults.length === 0 ? (
                <p className="text-sm text-slate-500">
                  {visibleModels.length === 0
                    ? 'Pilih setidaknya satu model untuk menampilkan hasil.'
                    : 'Tidak ada hasil eksperimen yang cocok dengan filter model dan dataset ini.'}
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead><tr className="border-b border-slate-200 text-left text-xs text-slate-500">
                      <th className="px-3 py-2">Model</th>
                      {activeMetricOptions.map(metric => <th key={metric.key} className="px-3 py-2 text-right">{metric.label}</th>)}
                    </tr></thead>
                    <tbody>{datasetResults.map(result => {
                      const matrixKey = `${datasetId}-${result.model_id}`;
                      const matrixId = `comparison-confusion-matrix-${datasetId}-${result.model_id}`;
                      return (
                        <Fragment key={matrixKey}>
                          <tr className="border-b border-slate-100">
                            <td className="px-3 py-2.5 font-medium text-slate-700">
                              <div>{modelDisplayName(result)}</div>
                              <button
                                type="button"
                                aria-expanded={Boolean(expandedMatrices[matrixKey])}
                                aria-controls={matrixId}
                                onClick={() => setExpandedMatrices(current => ({
                                  ...current,
                                  [matrixKey]: !current[matrixKey],
                                }))}
                                className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:text-blue-800"
                              >
                                <ChevronRight
                                  size={14}
                                  className={`transition-transform ${expandedMatrices[matrixKey] ? 'rotate-90' : ''}`}
                                />
                                Confusion Matrix
                              </button>
                            </td>
                            {activeMetricOptions.map(metric => (
                              <td key={metric.key} className={`px-3 py-2.5 text-right tabular-nums ${metric.key === 'macro_f1' ? 'font-semibold' : ''}`}>
                                {formatMetricValue(result[metric.key])}
                              </td>
                            ))}
                          </tr>
                          {expandedMatrices[matrixKey] && (
                            <tr className="border-b border-slate-100 bg-slate-50">
                              <td colSpan={activeMetricOptions.length + 1} className="px-3 py-4">
                                <section id={matrixId} aria-label={`Confusion Matrix ${modelDisplayName(result)} ${DATASET_NAME_MAP[datasetId]}`}>
                                  <h3 className="mb-3 text-sm font-semibold text-slate-800">Confusion Matrix · {modelDisplayName(result)}</h3>
                                  {result.confusion_matrix ? (
                                    <div className="overflow-x-auto">
                                      <table className="min-w-[320px] border-collapse text-sm text-slate-700">
                                        <thead>
                                          <tr>
                                            <th className="border border-slate-200 bg-white p-2 text-left">Aktual / Prediksi</th>
                                            {result.confusion_matrix.labels.map(label => (
                                              <th key={label} className="border border-slate-200 bg-white p-2 text-center">{label}</th>
                                            ))}
                                          </tr>
                                        </thead>
                                        <tbody>
                                          {result.confusion_matrix.labels.map((actualLabel, actualIndex) => (
                                            <tr key={actualLabel}>
                                              <th className="border border-slate-200 bg-white p-2 text-left font-medium">{actualLabel}</th>
                                              {result.confusion_matrix?.labels.map((predictedLabel, predictedIndex) => (
                                                <td key={`${actualLabel}-${predictedLabel}`} className="border border-slate-200 bg-white p-2 text-center tabular-nums">
                                                  {result.confusion_matrix?.matrix[actualIndex][predictedIndex]}
                                                </td>
                                              ))}
                                            </tr>
                                          ))}
                                        </tbody>
                                      </table>
                                    </div>
                                  ) : (
                                    <p className="text-sm text-slate-500">Confusion matrix belum tersedia.</p>
                                  )}
                                </section>
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      );
                    })}</tbody>
                  </table>
                </div>
              )}
            </CardBody>
          </Card>
        );
      })}
    </div>
  );
}
