import { Fragment, useEffect, useMemo, useState } from 'react';
import { ArrowLeft, ChevronRight, Database, Info } from 'lucide-react';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { api, type BatchAnalytics, type DatasetReviewSample, type DatasetStatus, type DatasetWordCloud, type ExperimentMetric, type ModelStatus, type RawDatasetRows } from '@/lib/api';
import type { ViewId } from '@/App';

interface DatasetDetailProps {
  datasetId: string;
  onNavigate: (view: ViewId, datasetId?: string) => void;
}

const DATASET_CHOICES = [
  { id: 'all', label: 'Semua Dataset' },
  { id: 'd1', label: 'D1 · Mendeley' },
  { id: 'd2', label: 'D2 · Kaggle' },
  { id: 'd3', label: 'D3 · Hugging Face' },
];
const SENTIMENT_DATASET_IDS = ['d1', 'd2', 'd3'] as const;
const DATASET_LABELS: Record<(typeof SENTIMENT_DATASET_IDS)[number], string> = {
  d1: 'D1 · Mendeley',
  d2: 'D2 · Kaggle',
  d3: 'D3 · Hugging Face',
};
type SentimentKey = 'positive' | 'neutral' | 'negative';
interface SentimentExample {
  dataset_id: string;
  dataset_name: string;
  review: DatasetReviewSample;
}
interface SentimentExamples {
  dataset_id: string;
  sentiment: SentimentKey;
  label: string;
  count: number;
  reviews: SentimentExample[];
}

const WORD_CLOUD_STYLES = {
  overall: 'border-slate-200 bg-slate-100 text-slate-700',
  positive: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  negative: 'border-rose-200 bg-rose-50 text-rose-700',
  neutral: 'border-sky-200 bg-sky-50 text-sky-700',
};

export function DatasetDetail({ datasetId, onNavigate }: DatasetDetailProps) {
  const [datasets, setDatasets] = useState<DatasetStatus[]>([]);
  const [dataset, setDataset] = useState<DatasetStatus | null>(null);
  const [experiments, setExperiments] = useState<ExperimentMetric[]>([]);
  const [analytics, setAnalytics] = useState<BatchAnalytics | null>(null);
  const [analyticsByDataset, setAnalyticsByDataset] = useState<Record<string, BatchAnalytics>>({});
  const [analyticsErrorsByDataset, setAnalyticsErrorsByDataset] = useState<Record<string, string>>({});
  const [models, setModels] = useState<ModelStatus[]>([]);
  const [modelsError, setModelsError] = useState('');
  const [analyticsMessage, setAnalyticsMessage] = useState('');
  const [combinedDistribution, setCombinedDistribution] = useState<Record<string, number> | null>(null);
  const [combinedDistributionError, setCombinedDistributionError] = useState('');
  const [combinedDistributionLoading, setCombinedDistributionLoading] = useState(false);
  const [wordCloud, setWordCloud] = useState<DatasetWordCloud | null>(null);
  const [wordCloudError, setWordCloudError] = useState('');
  const [expandedMatrices, setExpandedMatrices] = useState<Record<string, boolean>>({});
  const [selectedSentiment, setSelectedSentiment] = useState<SentimentKey | null>('positive');
  const [sentimentExamples, setSentimentExamples] = useState<SentimentExamples | null>(null);
  const [sentimentExamplesLoading, setSentimentExamplesLoading] = useState(false);
  const [sentimentExamplesError, setSentimentExamplesError] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [wordCloudLoading, setWordCloudLoading] = useState(true);
  const [rawDatasets, setRawDatasets] = useState<Record<string, RawDatasetRows>>({});
  const [rawLoading, setRawLoading] = useState(false);
  const [rawError, setRawError] = useState('');

  const combinedStats = useMemo(() => {
    const totals = datasets.filter(item => ['d1', 'd2', 'd3'].includes(item.id)).reduce(
      (summary, item) => {
        summary.totalReviews += item.total_reviews ?? 0;
        summary.processedReviews += item.processed_reviews ?? 0;
        summary.available += item.available ? 1 : 0;
        summary.labelAvailable += item.label_available ? 1 : 0;
        return summary;
      },
      { totalReviews: 0, processedReviews: 0, available: 0, labelAvailable: 0 },
    );

    return totals;
  }, [datasets]);
  const isAllDataset = datasetId === 'all';
  const sourceLabelDistribution = isAllDataset
    ? combinedDistribution
    : analytics?.source_label_distribution ?? null;
  const sourceLabelTotal = Object.values(sourceLabelDistribution ?? {})
    .reduce((total, count) => total + count, 0);
  const selectedLabelCount = selectedSentiment
    ? sourceLabelDistribution?.[selectedSentiment] ?? 0
    : 0;
  const emptyTextRows = isAllDataset
    ? datasets.filter(item => SENTIMENT_DATASET_IDS.includes(item.id as (typeof SENTIMENT_DATASET_IDS)[number]))
      .reduce((total, item) => total + (item.missing_text_rows ?? 0), 0)
    : dataset?.missing_text_rows ?? 0;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setDataset(null);
    setAnalytics(null);
    setAnalyticsByDataset({});
    setAnalyticsErrorsByDataset({});
    setAnalyticsMessage('');
    setError('');

    const datasetRequest = datasetId === 'all' ? api.datasets() : api.datasets();
    const experimentRequest = datasetId === 'all' ? api.experiments() : api.experiments(datasetId);

    Promise.all([datasetRequest, experimentRequest])
      .then(async ([datasetsResult, experimentData]) => {
        if (!active) return;
        setDatasets(datasetsResult);
        if (datasetId === 'all') {
          setExperiments(experimentData.results);
          return;
        }

        const selectedDataset = datasetsResult.find(item => item.id === datasetId) ?? null;
        setDataset(selectedDataset);
        setExperiments(experimentData.results);
        try {
          const result = await api.analytics(datasetId);
          if (active) setAnalytics(result);
        } catch (cause) {
          if (active && cause instanceof Error) setAnalyticsMessage('Hasil analisis belum tersedia.');
        }
      })
      .catch(() => {
        if (active) setError('Informasi dataset tidak dapat dimuat.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, [datasetId]);

  useEffect(() => {
    let active = true;
    setModels([]);
    setModelsError('');
    api.models(datasetId === 'all' ? undefined : datasetId)
      .then(result => {
        if (active) setModels(result.models);
      })
      .catch(cause => {
        if (active) setModelsError(cause instanceof Error ? cause.message : 'Informasi model tidak dapat dimuat.');
      });

    return () => { active = false; };
  }, [datasetId]);

  useEffect(() => {
    if (datasetId !== 'all') {
      setCombinedDistribution(null);
      setCombinedDistributionError('');
      setCombinedDistributionLoading(false);
      setAnalyticsByDataset({});
      setAnalyticsErrorsByDataset({});
      return;
    }

    let active = true;
    setCombinedDistribution(null);
    setCombinedDistributionError('');
    setAnalyticsByDataset({});
    setAnalyticsErrorsByDataset({});
    setCombinedDistributionLoading(true);
    Promise.allSettled(SENTIMENT_DATASET_IDS.map(id => api.analytics(id)))
      .then(outcomes => {
        if (!active) return;
        const totals: Record<string, number> = {};
        const analyticsResults: Record<string, BatchAnalytics> = {};
        const analyticsErrors: Record<string, string> = {};
        for (const [index, outcome] of outcomes.entries()) {
          const datasetId = SENTIMENT_DATASET_IDS[index];
          if (outcome.status === 'rejected') {
            analyticsErrors[datasetId] = outcome.reason instanceof Error
              ? outcome.reason.message
              : 'Hasil analisis tidak dapat dimuat.';
            continue;
          }
          analyticsResults[datasetId] = outcome.value;
          for (const [label, count] of Object.entries(outcome.value.source_label_distribution)) {
            totals[label] = (totals[label] ?? 0) + count;
          }
        }
        setAnalyticsByDataset(analyticsResults);
        setAnalyticsErrorsByDataset(analyticsErrors);
        if (Object.keys(analyticsErrors).length) {
          setCombinedDistributionError('Sebaran label gabungan belum lengkap karena hasil analisis salah satu dataset tidak tersedia.');
        } else {
          setCombinedDistribution(totals);
        }
      })
      .finally(() => {
        if (active) setCombinedDistributionLoading(false);
      });

    return () => { active = false; };
  }, [datasetId]);

  useEffect(() => {
    let active = true;
    setWordCloudLoading(true);
    setWordCloud(null);
    setWordCloudError('');

    api.wordCloud(datasetId)
      .then(result => {
        if (active) setWordCloud(result);
      })
      .catch(() => {
        if (active) setWordCloudError('Data kata tidak dapat dimuat. Silakan coba lagi nanti.');
      })
      .finally(() => {
        if (active) setWordCloudLoading(false);
      });

    return () => { active = false; };
  }, [datasetId]);

  useEffect(() => {
    let active = true;
    setRawLoading(true);
    setRawError('');
    setRawDatasets({});
    const ids = datasetId === 'all' ? SENTIMENT_DATASET_IDS : [datasetId];
    Promise.all(ids.map(id => api.rawDataset(id, 0, 500)))
      .then(results => {
        if (!active) return;
        setRawDatasets(Object.fromEntries(results.map(result => [result.dataset_id, result])));
      })
      .catch(cause => {
        if (active) setRawError(cause instanceof Error ? cause.message : 'Data mentah tidak dapat dimuat.');
      })
      .finally(() => {
        if (active) setRawLoading(false);
      });
    return () => { active = false; };
  }, [datasetId]);

  useEffect(() => {
    if (!selectedSentiment) {
      setSentimentExamples(null);
      setSentimentExamplesError('');
      setSentimentExamplesLoading(false);
      return;
    }

    let active = true;
    setSentimentExamplesLoading(true);
    setSentimentExamples(null);
    setSentimentExamplesError('');
    const selectedDatasetIds = datasetId === 'all' ? SENTIMENT_DATASET_IDS : [datasetId];
    Promise.all(selectedDatasetIds.map(id => api.datasetReviews(id, selectedSentiment)))
      .then(results => {
        if (!active) return;
        const reviews = results.flatMap(result => result.reviews.map(review => ({
          dataset_id: result.dataset_id,
          dataset_name: DATASET_LABELS[result.dataset_id as keyof typeof DATASET_LABELS] ?? result.dataset_id.toUpperCase(),
          review,
        }))).slice(0, 3);
        setSentimentExamples({
          dataset_id: datasetId,
          sentiment: selectedSentiment,
          label: sentimentLabel(selectedSentiment),
          count: results.reduce((total, result) => total + result.count, 0),
          reviews,
        });
      })
      .catch(cause => {
        if (active) {
          setSentimentExamplesError(cause instanceof Error ? cause.message : 'Contoh ulasan tidak dapat dimuat.');
        }
      })
      .finally(() => {
        if (active) setSentimentExamplesLoading(false);
      });

    return () => { active = false; };
  }, [datasetId, selectedSentiment]);

  return (
    <div className="flex flex-col gap-6 animate-fade-in">
      <button onClick={() => onNavigate('dashboard')} className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700"><ArrowLeft size={14} /> Kembali ke Research Dashboard</button>
      <section aria-labelledby="dataset-picker-title">
        <h1 id="dataset-picker-title" className="mb-3 text-sm font-semibold text-slate-700">Pilih Dataset</h1>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Pilih dataset">
          {DATASET_CHOICES.map(item => (
            <button
              key={item.id}
              type="button"
              onClick={() => onNavigate('dataset', item.id)}
              aria-pressed={datasetId === item.id}
              className={`rounded-lg border px-4 py-2 text-sm transition-colors ${datasetId === item.id ? 'border-blue-600 bg-blue-50 font-semibold text-blue-700' : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'}`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </section>

      {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
      {loading && <p className="text-sm text-slate-500">Memuat informasi dataset…</p>}

      {isAllDataset && !loading && (
        <>
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-600"><Database size={20} /></div>
            <div>
              <h1 className="text-2xl font-bold text-slate-800">Semua Dataset</h1>
              <p className="mt-1 text-sm text-slate-500">Data dari D1, D2, dan D3 digabung tanpa menghapus ulasan yang sama atau mirip.</p>
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            <Stat label="Dataset tersedia" value={`${combinedStats.available}/${datasets.filter(item => ['d1', 'd2', 'd3'].includes(item.id)).length}`} />
            <Stat label="Jumlah baris" value={combinedStats.totalReviews.toLocaleString()} />
            <Stat label="Baris berlabel sumber" value={combinedDistribution ? sourceLabelTotal.toLocaleString() : 'Belum tersedia'} />
          </div>

          <DatasetOverviewCards
            datasets={datasets}
            analyticsByDataset={analyticsByDataset}
            analyticsErrors={analyticsErrorsByDataset}
            models={models}
            modelsError={modelsError}
          />
          <RawDatasetCards
            className="order-2"
            ids={SENTIMENT_DATASET_IDS}
            rawDatasets={rawDatasets}
            loading={rawLoading}
            error={rawError}
            onLoadMore={async (id, offset) => {
              const result = await api.rawDataset(id, offset, 500);
              setRawDatasets(current => {
                const previous = current[id];
                if (!previous) return { ...current, [id]: result };
                return {
                  ...current,
                  [id]: {
                    ...result,
                    offset: 0,
                    rows: [...previous.rows, ...result.rows],
                  },
                };
              });
            }}
          />
        </>
      )}

      {!loading && (isAllDataset || dataset) && (
        <Card className="order-4">
          <CardHeader
            title="Sebaran label sentimen"
            subtitle="Jumlah dan persentase dihitung dari label sentimen asli sumber; statistik gabungan tidak menghapus duplikasi lintas dataset."
          />
          <CardBody>
            {combinedDistributionLoading && <p className="text-sm text-slate-500">Memuat sebaran label gabungan…</p>}
            {combinedDistributionError && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{combinedDistributionError}</p>}
            {!combinedDistributionLoading && !combinedDistributionError && sourceLabelDistribution && Object.keys(sourceLabelDistribution).length ? (() => {
              const labels: SentimentKey[] = ['positive', 'neutral', 'negative'];
              const distribution = labels.map(key => ({
                key,
                label: sentimentLabel(key),
                value: sourceLabelDistribution[key] ?? 0,
              }));
              return (
                <>
                  <SentimentBarChart
                    data={distribution}
                    selected={selectedSentiment}
                    onSelect={value => setSelectedSentiment(value)}
                  />
                  <p className="mt-3 text-xs leading-5 text-slate-500">
                    Statistik menggunakan semua baris dengan label sumber. {emptyTextRows > 0
                      ? `${emptyTextRows.toLocaleString()} baris berlabel tidak memiliki teks ulasan; baris tersebut tetap masuk statistik, tetapi tidak digunakan sebagai contoh.`
                      : 'Contoh ulasan hanya diambil dari teks yang tersedia.'}
                  </p>
                  {selectedSentiment && (
                    <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <div className="mb-3 flex items-center justify-between gap-3">
                        <div>
                          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">Kategori dipilih</p>
                          <h4 className="text-base font-semibold text-slate-800">{sentimentLabel(selectedSentiment)}</h4>
                        </div>
                        <button
                          type="button"
                          onClick={() => setSelectedSentiment(null)}
                          className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:border-slate-300"
                        >
                          Hapus pilihan
                        </button>
                      </div>

                      <p className="mb-3 text-sm text-slate-600">
                        {selectedLabelCount.toLocaleString()} baris berlabel {sentimentLabel(selectedSentiment).toLowerCase()} pada cakupan pilihan.
                      </p>
                      {sentimentExamplesLoading ? (
                        <p className="text-sm text-slate-500">Memuat contoh ulasan…</p>
                      ) : sentimentExamplesError ? (
                        <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{sentimentExamplesError}</p>
                      ) : sentimentExamples && sentimentExamples.reviews.length ? (
                        <>
                          <p className="mb-3 text-xs text-slate-500">
                            Menampilkan maksimal tiga ulasan aktual dengan teks tersedia.
                          </p>
                          <div className="space-y-3">
                            {sentimentExamples.reviews.map(({ dataset_name, review }, index) => (
                              <div key={`${review.review_id}-${index}`} className="rounded-lg border border-slate-200 bg-white p-3">
                                <div className="mb-1 flex flex-wrap items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                                  <span>Contoh {index + 1}</span>
                                  {isAllDataset && <span>· {dataset_name}</span>}
                                  <span>· Label sumber: {review.source_label}</span>
                                </div>
                                <p className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{review.review_text}</p>
                              </div>
                            ))}
                          </div>
                        </>
                      ) : (
                        <p className="text-sm text-slate-500">Belum ada contoh ulasan dengan teks tersedia untuk kategori ini.</p>
                      )}
                    </div>
                  )}
                </>
              );
            })() : !combinedDistributionLoading && !combinedDistributionError ? (
              <p className="text-sm text-slate-500">{dataset?.label_available === false ? 'Data sumber ini tidak memiliki label sentimen.' : 'Sebaran label belum tersedia.'}</p>
            ) : null}
          </CardBody>
        </Card>
      )}

      {isAllDataset && !loading && experiments.length > 0 && (
        <Card className="order-5">
          <CardHeader title="Hasil Uji Model" subtitle="Hasil penilaian model untuk ketiga dataset." />
          <CardBody>
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead><tr className="border-b border-slate-200 text-left text-xs text-slate-500"><th className="px-3 py-2">Dataset</th><th className="px-3 py-2">Model</th><th className="px-3 py-2 text-right">Accuracy</th><th className="px-3 py-2 text-right">Precision</th><th className="px-3 py-2 text-right">Recall</th><th className="px-3 py-2 text-right">Macro F1-score</th></tr></thead>
                <tbody>{experiments.map(result => (
                  <tr key={`${result.dataset_id}-${result.model_id}`} className="border-b border-slate-100">
                    <td className="px-3 py-2">{DATASET_LABELS[result.dataset_id as keyof typeof DATASET_LABELS]}</td>
                    <td className="px-3 py-2">{result.model_name}</td>
                    <td className="px-3 py-2 text-right">{formatPercent(result.accuracy)}</td>
                    <td className="px-3 py-2 text-right">{formatMetricValue(result.precision)}</td>
                    <td className="px-3 py-2 text-right">{formatMetricValue(result.recall)}</td>
                    <td className="px-3 py-2 text-right font-semibold">{formatPercent(result.macro_f1)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </CardBody>
        </Card>
      )}

      {!loading && !isAllDataset && !dataset && !error && (
        <p role="status" className="text-sm text-slate-500">Informasi untuk dataset ini belum tersedia.</p>
      )}

      {!isAllDataset && dataset && (
        <>
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-600"><Database size={20} /></div>
            <div>
              <h1 className="text-2xl font-bold text-slate-800">{dataset.name}</h1>
              <p className="mt-1 text-sm text-slate-500">Sumber: {dataset.source}</p>
            </div>
          </div>

          <Card className="order-1">
            <CardHeader title="Informasi dataset" subtitle="Nama kolom yang digunakan pada data ini." />
            <CardBody>
              <dl className="grid gap-4 text-sm md:grid-cols-3">
                <Field label="Sumber" value={dataset.source} />
                <Field label="Status file" value={dataset.available ? 'Tersedia' : 'Belum tersedia'} />
                <Field label="Jumlah baris data" value={dataset.total_reviews?.toLocaleString() ?? 'Belum diketahui'} />
                <Field label="Kolom ulasan" value={dataset.text_column} />
                <Field label="Label sentimen" value={dataset.label_available ? dataset.label_column : `${dataset.label_column} (tidak tersedia)`} />
                <Field label="Jumlah model tersedia" value={modelsError ? 'Tidak tersedia' : String(models.filter(model => model.dataset_id === dataset.id && model.available).length)} />
                <Field label="Jumlah ulasan dianalisis" value={analytics?.processed_reviews.toLocaleString() ?? (dataset.processed ? dataset.processed_reviews.toLocaleString() : 'Belum tersedia')} />
                <Field label="Ulasan dengan aspek" value={analytics?.aspect_covered_reviews.toLocaleString() ?? 'Belum dihitung'} />
                <Field label="Nilai bintang" value={dataset.rating_column} />
                <Field label="Teks kosong" value={dataset.missing_text_rows?.toLocaleString() ?? 'Belum diketahui'} />
                <Field label="Label kosong" value={dataset.missing_label_rows?.toLocaleString() ?? (dataset.label_available ? '0' : 'Tidak tersedia')} />
              </dl>
              <div className="mt-4">
                <h3 className="text-xs font-medium text-slate-500">Kolom pada file data</h3>
                {dataset.columns.length ? (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {dataset.columns.map(column => <span key={column} className="rounded bg-slate-100 px-2 py-1 text-xs text-slate-600">{column}</span>)}
                  </div>
                ) : <p className="mt-2 text-sm text-slate-500">Daftar kolom belum tersedia.</p>}
              </div>
              <div className="mt-5 border-t border-slate-200 pt-4">
                <h3 className="mb-3 text-xs font-semibold text-slate-700">Distribusi label sentimen sumber</h3>
                {dataset.label_available && analytics?.source_label_distribution
                  ? <SourceSentimentDistribution values={analytics.source_label_distribution} />
                  : <p className="text-sm text-slate-500">{dataset.label_available ? analyticsMessage || 'Distribusi label sumber belum tersedia.' : 'Kolom label sentimen tidak tersedia pada dataset ini.'}</p>}
              </div>
              {dataset.note && <p className="mt-4 text-sm text-amber-700">File data belum dapat digunakan.</p>}
            </CardBody>
          </Card>

          <RawDatasetCards
            className="order-3"
            ids={[datasetId as (typeof SENTIMENT_DATASET_IDS)[number]]}
            rawDatasets={rawDatasets}
            loading={rawLoading}
            error={rawError}
            onLoadMore={async (id, offset) => {
              const result = await api.rawDataset(id, offset, 500);
              setRawDatasets(current => {
                const previous = current[id];
                if (!previous) return { ...current, [id]: result };
                return {
                  ...current,
                  [id]: {
                    ...result,
                    offset: 0,
                    rows: [...previous.rows, ...result.rows],
                  },
                };
              });
            }}
          />

          <Card className="order-5">
            <CardHeader title="Hasil uji model" subtitle="Hasil penilaian model untuk sentimen keseluruhan." />
            <CardBody>
              {experiments.length ? (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-left text-xs text-slate-500">
                        <th className="px-3 py-2 font-medium">Model</th>
                        <th className="px-3 py-2 font-medium text-right">Accuracy</th>
                        <th className="px-3 py-2 font-medium text-right">Precision</th>
                        <th className="px-3 py-2 font-medium text-right">Recall</th>
                        <th className="px-3 py-2 font-medium text-right">Macro F1-score</th>
                      </tr>
                    </thead>
                    <tbody>
                      {experiments.map(result => {
                        const matrixKey = `${datasetId}-${result.model_id}`;
                        return (
                        <Fragment key={matrixKey}>
                          <tr className="border-b border-slate-100">
                            <td className="px-3 py-2.5 font-medium text-slate-700">
                              <div>{result.model_name}</div>
                              <button
                                type="button"
                                aria-expanded={Boolean(expandedMatrices[matrixKey])}
                                aria-controls={`confusion-matrix-${datasetId}-${result.model_id}`}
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
                            <td className="px-3 py-2.5 text-right tabular-nums">{formatPercent(result.accuracy)}</td>
                            <td className="px-3 py-2.5 text-right tabular-nums">{formatMetricValue(result.precision)}</td>
                            <td className="px-3 py-2.5 text-right tabular-nums">{formatMetricValue(result.recall)}</td>
                            <td className="px-3 py-2.5 text-right font-semibold tabular-nums">{formatPercent(result.macro_f1)}</td>
                          </tr>
                          {expandedMatrices[matrixKey] && (
                            <tr className="border-b border-slate-100 bg-slate-50">
                              <td colSpan={5} className="px-3 py-4">
                                <section id={`confusion-matrix-${datasetId}-${result.model_id}`} aria-label={`Confusion Matrix ${result.model_name}`}>
                                  <h3 className="mb-3 text-sm font-semibold text-slate-800">Confusion Matrix · {result.model_name}</h3>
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
                      })}
                    </tbody>
                  </table>
                </div>
              ) : <p className="text-sm text-slate-500">Hasil uji model belum tersedia.</p>}
            </CardBody>
          </Card>

          {!analytics && analyticsMessage && <p role="status" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{analyticsMessage}</p>}
        </>
      )}

      <Card className="order-6">
        <CardHeader
          title="Word Cloud"
          subtitle={isAllDataset ? 'Data dari D1, D2, dan D3 digabung tanpa menghapus ulasan yang sama atau mirip.' : `Data dari ${dataset?.source ?? datasetId.toUpperCase()}.`}
          action={<span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-1 text-[10px] font-medium text-slate-600"><Info size={12} /> Dari ulasan</span>}
        />
        <CardBody>
          {wordCloudLoading && <p className="text-sm text-slate-500">Memuat kata-kata…</p>}
          {wordCloudError && <p className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">Kata-kata tidak dapat dimuat: {wordCloudError}</p>}

          {!wordCloudLoading && !wordCloudError && wordCloud && (
            <div className="space-y-6">
              <WordCloudSection words={wordCloud.overall} kind="overall" showTitle={false} />

              <div className="grid gap-4 md:grid-cols-3">
                <WordCloudSection words={wordCloud.positive} kind="positive" showTitle />
                <WordCloudSection words={wordCloud.negative} kind="negative" showTitle />
                <WordCloudSection words={wordCloud.neutral} kind="neutral" showTitle />
              </div>
            </div>
          )}

          {!wordCloudLoading && !wordCloudError && !wordCloud && (
            <p className="text-sm text-slate-500">Belum ada data kata untuk ditampilkan.</p>
          )}
        </CardBody>
      </Card>
    </div>
  );
}

function DatasetOverviewCards({
  datasets,
  analyticsByDataset,
  analyticsErrors,
  models,
  modelsError,
}: {
  datasets: DatasetStatus[];
  analyticsByDataset: Record<string, BatchAnalytics>;
  analyticsErrors: Record<string, string>;
  models: ModelStatus[];
  modelsError: string;
}) {
  const selected = datasets.filter(item => SENTIMENT_DATASET_IDS.includes(item.id as (typeof SENTIMENT_DATASET_IDS)[number]));
  return (
    <Card className="order-1">
      <CardHeader title="Status dan distribusi dataset" subtitle="Karakteristik sumber dan label sentimen untuk setiap dataset." />
      <CardBody>
        <div className="space-y-4">
          {selected.map(item => (
            <div key={item.id} className="rounded-lg border border-slate-200 p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-slate-800">{DATASET_LABELS[item.id as keyof typeof DATASET_LABELS]} — {item.name}</h3>
                  <p className="mt-1 text-xs text-slate-500">Sumber: {item.source}</p>
                </div>
                <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${item.available ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                  {item.available ? 'File tersedia' : 'File belum ditemukan'}
                </span>
              </div>
              <div className="mt-4 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Kolom ulasan" value={item.text_column} />
                <Field label="Kolom label sentimen" value={`${item.label_column} (${item.label_available ? 'tersedia' : 'tidak tersedia'})`} />
                <Field label="Jumlah baris data" value={item.total_reviews?.toLocaleString() ?? 'Belum diketahui'} />
                <Field label="Model tersedia" value={modelsError ? 'Tidak tersedia' : String(models.filter(model => model.dataset_id === item.id && model.available).length)} />
                <Field label="Ulasan berhasil dianalisis" value={analyticsByDataset[item.id]?.processed_reviews.toLocaleString() ?? (item.processed ? item.processed_reviews.toLocaleString() : 'Belum tersedia')} />
              </div>
              {analyticsErrors[item.id] && (
                <p className="mt-3 text-xs text-amber-700">Distribusi label tidak dapat dimuat: {analyticsErrors[item.id]}</p>
              )}
              {item.label_available ? (
                <div className="mt-4 border-t border-slate-200 pt-4">
                  <h4 className="mb-3 text-xs font-semibold text-slate-700">Distribusi label sentimen sumber</h4>
                  {analyticsByDataset[item.id]
                    ? <SourceSentimentDistribution values={analyticsByDataset[item.id].source_label_distribution} />
                    : !analyticsErrors[item.id] && <p className="text-sm text-slate-500">Distribusi label belum tersedia.</p>}
                </div>
              ) : (
                <p className="mt-4 border-t border-slate-200 pt-4 text-sm text-slate-500">Kolom label sentimen tidak tersedia pada dataset ini.</p>
              )}
              <div className="mt-4">
                <h4 className="text-xs text-slate-500">Kolom pada dataset</h4>
                {item.columns.length ? (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {item.columns.map(column => <span key={column} className="rounded bg-slate-100 px-2 py-1 text-xs text-slate-600">{column}</span>)}
                  </div>
                ) : <p className="mt-2 text-sm text-slate-500">Daftar kolom belum tersedia.</p>}
              </div>
            </div>
          ))}
        </div>
      </CardBody>
    </Card>
  );
}

function SourceSentimentDistribution({ values }: { values: Record<string, number> }) {
  const sentiments: Array<{ key: SentimentKey; label: string; color: string }> = [
    { key: 'positive', label: 'Positif', color: 'bg-emerald-500' },
    { key: 'negative', label: 'Negatif', color: 'bg-rose-500' },
    { key: 'neutral', label: 'Netral', color: 'bg-amber-400' },
  ];
  const distribution = sentiments.map(sentiment => ({
    ...sentiment,
    count: values[sentiment.key] ?? values[
      sentiment.key === 'positive' ? 'positif' : sentiment.key === 'negative' ? 'negatif' : 'netral'
    ] ?? 0,
  }));
  const total = distribution.reduce((sum, item) => sum + item.count, 0);

  if (!total) return <p className="text-sm text-slate-500">Distribusi label sentimen belum tersedia.</p>;

  return (
    <div className="space-y-2.5">
      {distribution.map(item => (
        <div key={item.key}>
          <div className="mb-1 flex justify-between gap-2 text-xs text-slate-600">
            <span>{item.label}</span>
            <span className="tabular-nums">{item.count.toLocaleString()} ({(item.count / total * 100).toFixed(1)}%)</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-slate-100">
            <div className={`h-full rounded-full ${item.color}`} style={{ width: `${item.count / total * 100}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function RawDatasetCards({
  ids,
  rawDatasets,
  loading,
  error,
  onLoadMore,
  className = '',
}: {
  ids: readonly (typeof SENTIMENT_DATASET_IDS)[number][];
  rawDatasets: Record<string, RawDatasetRows>;
  loading: boolean;
  error: string;
  onLoadMore: (id: string, offset: number) => Promise<void>;
  className?: string;
}) {
  return (
    <Card className={className}>
      <CardHeader title="Data Mentah Dataset" subtitle="Seluruh kolom dan baris file sumber. Tabel menggunakan pemuatan bertahap." />
      <CardBody>
        {loading && <p className="text-sm text-slate-500">Memuat data mentah…</p>}
        {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
        <div className="space-y-5">
          {ids.map(id => {
            const data = rawDatasets[id];
            if (!data) return null;
            const loadedCount = data.offset + data.rows.length;
            return (
              <section key={id}>
                <div className="mb-2 flex items-center justify-between gap-3">
                  <h3 className="text-sm font-semibold text-slate-800">{DATASET_LABELS[id]}</h3>
                  <span className="text-xs text-slate-500">{data.total_rows.toLocaleString()} baris · {data.columns.length} kolom</span>
                </div>
                <div className="max-h-64 overflow-auto rounded-lg border border-slate-200">
                  <table className="w-max min-w-full table-fixed border-collapse text-xs">
                  <colgroup>
                    {data.columns.map(column => <col key={column} style={{ width: '16rem' }} />)}
                  </colgroup>
                    <thead className="sticky top-0 z-10 bg-slate-100">
                      <tr>
                        {data.columns.map(column => (
                        <th key={column} title={column} className="break-words border-b border-r border-slate-200 px-3 py-2 text-left font-semibold text-slate-700">{column}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {data.rows.map((row, rowIndex) => (
                        <tr key={`${data.offset}-${rowIndex}`} className="bg-white">
                          {data.columns.map(column => (
                            <td key={column} className="align-top border-b border-r border-slate-100 px-3 py-2 text-slate-600">
                              <div className="max-h-24 overflow-y-auto whitespace-pre-wrap break-words [overflow-wrap:anywhere]">
                                {row[column] === '' || row[column] == null ? <span className="text-slate-300">Kosong</span> : row[column]}
                              </div>
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {loadedCount < data.total_rows && (
                  <button type="button" onClick={() => void onLoadMore(id, loadedCount)} className="mt-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50">
                    Muat 500 baris berikutnya ({loadedCount.toLocaleString()} dari {data.total_rows.toLocaleString()})
                  </button>
                )}
              </section>
            );
          })}
        </div>
      </CardBody>
    </Card>
  );
}

function WordCloudSection({
  words,
  kind,
  showTitle,
}: {
  words: Array<{ word: string; count: number }>;
  kind: 'overall' | 'positive' | 'negative' | 'neutral';
  showTitle: boolean;
}) {
  const displayWords = words.slice(0, 15);
  const maxCount = displayWords.reduce((highest, item) => Math.max(highest, item.count), 0) || 1;
  const title = kind === 'overall' ? 'Kata yang paling sering muncul' : kind === 'positive' ? 'Ulasan Positif' : kind === 'negative' ? 'Ulasan Negatif' : 'Ulasan Netral';

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 word-cloud-section">
      {showTitle && <h3 className="text-sm font-semibold text-slate-800">{title}</h3>}

      {displayWords.length === 0 ? (
        <p className="mt-4 text-sm text-slate-500">Belum tersedia data untuk sentimen ini.</p>
      ) : (
        <div className="word-cloud-words mt-4 flex min-h-[180px] flex-wrap items-center justify-center gap-3 rounded-lg border border-slate-200 bg-white p-4">
          {displayWords.map(item => (
            <span
              key={`${kind}-${item.word}`}
              title={`${item.word}: ${item.count} kali`}
              className={`word-cloud-word inline-flex items-center font-medium transition-transform hover:scale-105 ${kind === 'overall' ? `rounded-full border px-2 py-1 ${WORD_CLOUD_STYLES[kind]}` : 'border-0 px-1 py-0.5 bg-transparent'} ${kind === 'positive' ? 'text-emerald-700' : kind === 'negative' ? 'text-rose-700' : kind === 'neutral' ? 'text-sky-700' : ''}`}
              style={{ fontSize: `${0.9 + (item.count / maxCount) * 1.5}rem` }}
            >
              {item.word}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function SentimentBarChart({
  data,
  selected,
  onSelect,
}: {
  data: Array<{ key: SentimentKey; label: string; value: number }>;
  selected: SentimentKey | null;
  onSelect: (value: SentimentKey) => void;
}) {
  const max = Math.max(...data.map(item => item.value), 1);
  const total = data.reduce((sum, item) => sum + item.value, 0);
  return (
    <div className="space-y-3">
      {data.map(item => {
        const active = selected === item.key;
        const width = `${(item.value / max) * 100}%`;
        const color = item.key === 'positive' ? 'bg-emerald-500' : item.key === 'neutral' ? 'bg-amber-400' : 'bg-rose-500';
        const percentage = total > 0 ? (item.value / total) * 100 : 0;
        return (
          <button
            key={item.key}
            type="button"
            aria-pressed={active}
            onClick={() => onSelect(item.key)}
            className={`w-full rounded-xl border p-3 text-left transition ${active ? 'border-slate-300 bg-slate-50 shadow-sm' : 'border-slate-200 bg-white hover:border-slate-300'}`}
          >
            <div className="mb-1 flex items-center justify-between text-xs font-medium text-slate-600">
              <span>{item.label}</span>
              <span>{item.value.toLocaleString()} · {percentage.toFixed(2)}%</span>
            </div>
            <div className="h-3 overflow-hidden rounded-full bg-slate-200">
              <div className={`h-full rounded-full ${color}`} style={{ width }} />
            </div>
          </button>
        );
      })}
    </div>
  );
}

function formatPercent(value?: number | null) {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return 'Tidak tersedia';
  }
  return `${(value * 100).toFixed(2)}%`;
}

function formatMetricValue(value?: number | null) {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return 'Tidak tersedia';
  }
  return `${(value * 100).toFixed(2)}%`;
}

function Stat({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">{label}</p><p className="mt-1 text-lg font-bold text-slate-800">{value}</p></div>;
}

function Field({ label, value }: { label: string; value: string }) {
  return <div><dt className="text-xs text-slate-500">{label}</dt><dd className="mt-1 font-medium text-slate-800">{value}</dd></div>;
}

function sentimentLabel(label: string) {
  const labels: Record<string, string> = {
    positive: 'Positif',
    positif: 'Positif',
    negative: 'Negatif',
    negatif: 'Negatif',
    neutral: 'Netral',
    netral: 'Netral',
  };
  return labels[label.toLowerCase()] ?? label;
}
