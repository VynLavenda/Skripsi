import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, ArrowLeft } from 'lucide-react';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { api, type AspectCooccurrences, type BatchAnalytics } from '@/lib/api';
import type { ViewId } from '@/App';

interface ImprovementProps {
  onNavigate: (view: ViewId) => void;
}

const ASPECTS = [
  { id: 'produk', name: 'Produk' },
  { id: 'harga', name: 'Harga' },
  { id: 'pengiriman', name: 'Pengiriman' },
  { id: 'seller', name: 'Seller' },
  { id: 'kemasan', name: 'Kemasan' },
];

export function Improvement({ onNavigate }: ImprovementProps) {
  const [datasetId, setDatasetId] = useState('d1');
  const [analytics, setAnalytics] = useState<BatchAnalytics | null>(null);
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);
  const [cooccurrences, setCooccurrences] = useState<AspectCooccurrences | null>(null);
  const [cooccurrenceLoading, setCooccurrenceLoading] = useState(false);
  const [cooccurrenceError, setCooccurrenceError] = useState('');
  const [selectedPair, setSelectedPair] = useState<[string, string] | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setAnalytics(null);
    const request = datasetId === 'all'
      ? Promise.all(['d1', 'd2', 'd3'].map(id => api.analytics(id)))
        .then(items => {
          const aspect_sentiment_distribution: Record<string, number> = {};
          for (const item of items) {
            for (const [key, value] of Object.entries(item.aspect_sentiment_distribution)) {
              aspect_sentiment_distribution[key] = (aspect_sentiment_distribution[key] ?? 0) + value;
            }
          }
          const processed_reviews = items.reduce((sum, item) => sum + item.processed_reviews, 0);
          const aspect_covered_reviews = items.reduce((sum, item) => sum + item.aspect_covered_reviews, 0);
          const aspect_mentions = items.reduce((sum, item) => sum + item.aspect_mentions, 0);
          return {
            ...items[0],
            dataset_id: 'all',
            method: 'gabungan sumber',
            processed_reviews,
            aspect_covered_reviews,
            aspect_mentions,
            aspect_coverage: processed_reviews ? aspect_covered_reviews / processed_reviews : 0,
            aspect_sentiment_distribution,
          } as BatchAnalytics;
        })
      : api.analytics(datasetId);
    request
      .then(data => { if (active) { setAnalytics(data); setMessage(''); } })
      .catch(error => {
        if (active) setMessage(error instanceof Error ? error.message : 'Analitik belum tersedia.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [datasetId]);

  useEffect(() => {
    let active = true;
    setCooccurrenceLoading(true);
    setCooccurrenceError('');
    setCooccurrences(null);
    setSelectedPair(null);
    api.aspectCooccurrences(datasetId)
      .then(data => { if (active) setCooccurrences(data); })
      .catch(error => {
        if (active) setCooccurrenceError(error instanceof Error ? error.message : 'Pasangan aspek belum dapat dihitung.');
      })
      .finally(() => { if (active) setCooccurrenceLoading(false); });
    return () => { active = false; };
  }, [datasetId]);

  const rows = useMemo(() => ASPECTS.map(aspect => {
    const distribution = analytics?.aspect_sentiment_distribution ?? {};
    const positive = distribution[`${aspect.id}:positive`] ?? 0;
    const neutral = distribution[`${aspect.id}:neutral`] ?? 0;
    const negative = distribution[`${aspect.id}:negative`] ?? 0;
    const total = positive + neutral + negative;
    return {
      ...aspect,
      positive,
      neutral,
      negative,
      total,
      negativePercent: total ? negative / total * 100 : 0,
    };
  }), [analytics]);

  return (
    <div className="space-y-6 animate-fade-in">
      <button onClick={() => onNavigate('dashboard')} className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700"><ArrowLeft size={14} /> Kembali ke Dashboard</button>
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-600"><AlertTriangle size={20} /></div>
        <div><h1 className="text-2xl font-bold text-slate-800">Analisis Sentimen Aspek</h1><p className="mt-0.5 text-sm text-slate-500">Distribusi dari hasil batch; bukan rekomendasi atau statistik simulasi.</p></div>
      </div>
      <label className="block max-w-xs text-xs font-medium text-slate-600">
        Dataset
        <select value={datasetId} onChange={event => setDatasetId(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-200 bg-white p-2.5 text-sm">
          <option value="all">Semua Dataset</option>
          <option value="d1">D1 · Mendeley</option><option value="d2">D2 · Tokopedia</option><option value="d3">D3 · Hugging Face</option>
        </select>
      </label>
      {loading && <p className="text-sm text-slate-500">Memuat analitik…</p>}
      {!loading && !analytics && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{message || 'Jalankan batch untuk melihat statistik aspek.'}</p>}
      {analytics && (
        <>
          <div className="grid md:grid-cols-3 gap-3">
            <Stat label="Ulasan selesai" value={analytics.processed_reviews.toLocaleString()} />
            <Stat label="Ulasan dengan aspek" value={analytics.aspect_covered_reviews.toLocaleString()} />
            <Stat label="Cakupan ekstraksi" value={`${(analytics.aspect_coverage * 100).toFixed(1)}%`} />
          </div>
          <Card>
            <CardHeader title="Distribusi hasil aspek" subtitle={`Metode batch: ${analytics.method}; jumlah mention: ${analytics.aspect_mentions.toLocaleString()}.`} />
            <CardBody>
              <div className="space-y-4">
                {rows.map(aspect => (
                  <div key={aspect.id} className="rounded-lg border border-slate-200 p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="text-sm font-semibold text-slate-800">{aspect.name}</span>
                      <span className="text-xs text-slate-500">{aspect.total.toLocaleString()} mention</span>
                    </div>
                    {aspect.total === 0 ? <p className="text-xs text-slate-500">Belum ada hasil untuk aspek ini.</p> : (
                      <>
                        <div className="flex h-3 overflow-hidden rounded-full">
                          <div className="bg-emerald-500" style={{ width: `${aspect.positive / aspect.total * 100}%` }} />
                          <div className="bg-amber-500" style={{ width: `${aspect.neutral / aspect.total * 100}%` }} />
                          <div className="bg-rose-500" style={{ width: `${aspect.negative / aspect.total * 100}%` }} />
                        </div>
                        <p className="mt-2 text-xs text-slate-600">
                          Positif {aspect.positive} · Netral {aspect.neutral} · Negatif {aspect.negative}
                          {' · '}porsi negatif {aspect.negativePercent.toFixed(1)}%
                        </p>
                      </>
                    )}
                  </div>
                ))}
              </div>
            </CardBody>
          </Card>
        </>
      )}
      <Card>
        <CardHeader
          title="Aspek yang Sering Muncul Bersamaan"
          subtitle="Perhitungan dari file aspek tersimpan, dikelompokkan berdasarkan identitas ulasan; persentase menggunakan ulasan dengan minimal satu aspek."
        />
        <CardBody>
          {cooccurrenceLoading && <p className="text-sm text-slate-500">Menghitung hubungan antar-aspek…</p>}
          {cooccurrenceError && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{cooccurrenceError}</p>}
          {cooccurrences && (
            <>
              <div className="grid gap-3 md:grid-cols-3">
                <Stat label="Ulasan dianalisis" value={cooccurrences.total_reviews_with_aspects.toLocaleString()} />
                <Stat label="Ulasan dengan minimal dua aspek" value={cooccurrences.reviews_with_multiple_aspects.toLocaleString()} />
                <Stat
                  label="Pasangan tertinggi"
                  value={cooccurrences.highest_pair
                    ? `${aspectName(cooccurrences.highest_pair.aspects[0])} – ${aspectName(cooccurrences.highest_pair.aspects[1])}`
                    : 'Belum tersedia'}
                />
              </div>

              {cooccurrences.highest_pair && (
                <p className="mt-3 text-xs text-slate-500">
                  Pasangan tertinggi: {cooccurrences.highest_pair.count.toLocaleString()} ulasan
                  ({cooccurrences.highest_pair.percentage.toFixed(2)}% dari ulasan dengan aspek).
                </p>
              )}

              <div className="mt-5 overflow-x-auto">
                <table className="min-w-[620px] border-collapse text-sm">
                  <thead>
                    <tr>
                      <th className="border border-slate-200 p-2 text-left">Aspek</th>
                      {cooccurrences.aspects.map(aspect => (
                        <th key={aspect} className="border border-slate-200 p-2 text-center">{aspectName(aspect)}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {cooccurrences.aspects.map(rowAspect => (
                      <tr key={rowAspect}>
                        <th className="border border-slate-200 p-2 text-left">{aspectName(rowAspect)}</th>
                        {cooccurrences.aspects.map(columnAspect => {
                          const count = cooccurrences.matrix[rowAspect]?.[columnAspect] ?? 0;
                          const isDiagonal = rowAspect === columnAspect;
                          const selected = selectedPair?.[0] === rowAspect && selectedPair?.[1] === columnAspect;
                          return (
                            <td
                              key={columnAspect}
                              title={isDiagonal ? undefined : `${aspectName(rowAspect)} – ${aspectName(columnAspect)}: ${count} ulasan`}
                              onClick={() => {
                                if (!isDiagonal) setSelectedPair(rowAspect < columnAspect ? [rowAspect, columnAspect] : [columnAspect, rowAspect]);
                              }}
                              className={`cursor-${isDiagonal ? 'default' : 'pointer'} border border-slate-200 p-2 text-center tabular-nums ${isDiagonal ? 'bg-slate-100 text-slate-400' : ''}`}
                              style={!isDiagonal ? { backgroundColor: heatColor(count, cooccurrences.pairs), color: count > 0 ? '#0f172a' : undefined } : undefined}
                            >
                              {isDiagonal ? '—' : selected ? <strong>{count}</strong> : count}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {selectedPair && (
                <p className="mt-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">
                  Pasangan {aspectName(selectedPair[0])} – {aspectName(selectedPair[1])}:{' '}
                  {cooccurrencePairCount(cooccurrences, selectedPair).toLocaleString()} ulasan
                </p>
              )}

              <div className="mt-5">
                <h3 className="mb-2 text-sm font-semibold text-slate-800">Pasangan paling sering muncul</h3>
                {cooccurrences.pairs.length ? (
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 text-left text-xs text-slate-500">
                          <th className="px-3 py-2">Pasangan aspek</th>
                          <th className="px-3 py-2 text-right">Jumlah</th>
                          <th className="px-3 py-2 text-right">Persentase</th>
                        </tr>
                      </thead>
                      <tbody>
                        {cooccurrences.pairs.map(pair => (
                          <tr key={pair.aspects.join('-')} className="border-b border-slate-100">
                            <td className="px-3 py-2 font-medium text-slate-700">{aspectName(pair.aspects[0])} – {aspectName(pair.aspects[1])}</td>
                            <td className="px-3 py-2 text-right tabular-nums">{pair.count.toLocaleString()}</td>
                            <td className="px-3 py-2 text-right tabular-nums">{pair.percentage.toFixed(2)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">Tidak ada pasangan aspek yang tersimpan.</p>
                )}
              </div>
            </>
          )}
        </CardBody>
      </Card>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">{label}</p><p className="mt-1 text-lg font-bold text-slate-800">{value}</p></div>;
}

function aspectName(aspect: string) {
  return ASPECTS.find(item => item.id === aspect)?.name ?? aspect;
}

function cooccurrencePairCount(cooccurrences: AspectCooccurrences, pair: [string, string]) {
  const found = cooccurrences.pairs.find(item =>
    item.aspects.includes(pair[0]) && item.aspects.includes(pair[1]),
  );
  return found?.count ?? 0;
}

function heatColor(count: number, pairs: AspectCooccurrences['pairs']) {
  const maximum = pairs.reduce((highest, pair) => Math.max(highest, pair.count), 0);
  if (!count || !maximum) return '#f8fafc';
  const intensity = count / maximum;
  const red = Math.round(237 - intensity * 100);
  const green = Math.round(244 - intensity * 95);
  const blue = Math.round(255 - intensity * 20);
  return `rgb(${red}, ${green}, ${blue})`;
}
