import { useState } from 'react';
import { AlertCircle, ArrowLeft, RotateCcw, Send, Sparkles } from 'lucide-react';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { SentimentBadge } from '@/components/ui/Badge';
import { api } from '@/lib/api';
import { SENTIMENT_COLORS } from '@/lib/colors';
import type { PredictionResult } from '@/types';
import type { ViewId } from '@/App';

interface AnalyzerProps {
  onNavigate: (view: ViewId) => void;
}

const MIXED_EXAMPLES = [
  'Pengiriman sangat lama dan kemasan kurang aman, tetapi kualitas produk yang diterima cukup baik.',
  'Harga produk sesuai kualitasnya, tetapi respons seller lambat dan proses pengiriman perlu ditingkatkan.',
  'Produk berfungsi dengan baik dan dikemas rapi, tetapi biaya pengiriman cukup mahal serta estimasi kedatangan kurang akurat.',
];

export function Analyzer({ onNavigate }: AnalyzerProps) {
  const [input, setInput] = useState('');
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleAnalyze() {
    const reviewText = input.trim();
    if (!reviewText.trim()) {
      setError('Masukkan teks ulasan sebelum dianalisis.');
      return;
    }
    setLoading(true);
    setError('');
    setResult(null);
    setInput(reviewText);
    try {
      const prediction = await api.analyze({ text: reviewText });
      setResult(prediction);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Analisis gagal.');
    } finally {
      setLoading(false);
    }
  }

  function handleExampleClick(example: string) {
    setInput(example);
    setError('');
    setResult(null);
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <button onClick={() => onNavigate('dashboard')} className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700 mb-3">
          <ArrowLeft size={14} /> Kembali ke Dashboard
        </button>
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-violet-50 text-violet-600 flex items-center justify-center">
            <Sparkles size={20} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">Analyzer Ulasan</h1>
            <p className="text-sm text-slate-500 mt-0.5">Analisis otomatis menggunakan sistem SENTIMIND.</p>
          </div>
        </div>
      </div>

      <Card>
        <CardHeader title="Analisis ulasan" subtitle="Anda hanya perlu memasukkan teks ulasan e-commerce." />
        <CardBody>
          <textarea
            value={input}
            onChange={event => { setInput(event.target.value); setResult(null); setError(''); }}
            maxLength={5000}
            placeholder="Contoh: Produk bagus, tetapi pengiriman lambat dan packing kurang aman."
            className="w-full h-32 px-4 py-3 rounded-lg border border-slate-200 text-sm text-slate-700 placeholder:text-slate-300 focus:outline-none focus:ring-2 focus:ring-violet-200 focus:border-violet-400 resize-none"
          />
          <div className="flex items-center justify-between mt-3">
            <span className="text-xs text-slate-400">{input.length}/5000 karakter</span>
            <div className="flex items-center gap-2">
              {(input || result) && <button onClick={() => { setInput(''); setResult(null); setError(''); }} disabled={loading} className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-50"><RotateCcw size={14} />Hapus</button>}
              <button onClick={() => void handleAnalyze()} disabled={loading} className="flex items-center gap-2 px-4 py-2 rounded-lg bg-violet-600 text-white text-sm font-medium hover:bg-violet-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors">
                {loading ? <><span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />Menganalisis...</> : <><Send size={14} />Analisis Ulasan</>}
              </button>
            </div>
          </div>
        </CardBody>
      </Card>

      {!result && (
        <Card>
          <CardHeader title="Contoh rekomendasi ulasan campuran" subtitle="Gunakan contoh kalimat ini sebagai panduan. Anda juga dapat memasukkan ulasan sendiri untuk melihat sentimen keseluruhan dan sentimen pada setiap aspek." />
          <CardBody>
            <div className="space-y-2">
              {MIXED_EXAMPLES.map((example, index) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => handleExampleClick(example)}
                  className="w-full rounded-lg border border-violet-200 bg-white px-3 py-3 text-left text-sm leading-6 text-slate-700 transition hover:border-violet-400 hover:bg-violet-50"
                >
                  <span className="mr-2 font-semibold text-violet-600">{index + 1}.</span>
                  {example}
                </button>
              ))}
            </div>
          </CardBody>
        </Card>
      )}

      {error && (
        <div role="alert" className="flex items-start gap-2 p-3 rounded-lg bg-rose-50 text-rose-700 text-sm">
          <AlertCircle size={16} className="mt-0.5 flex-shrink-0" />{error}
        </div>
      )}
      {result && (
        <div className="space-y-4 animate-fade-in">
          <Card>
            <CardBody>
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold text-slate-800">Sentimen keseluruhan</h3>
                <SentimentBadge label={result.overall_sentiment} size="md" />
              </div>
              <p className="bg-slate-50 rounded-lg p-3 text-sm text-slate-700 italic">“{result.text}”</p>
              <p className="mt-3 text-xs text-slate-500">
                {result.method === 'ensemble'
                  ? 'Analisis dilakukan menggunakan kombinasi model Machine Learning dan Deep Learning.'
                  : 'Analisis menggunakan metode lexicon karena model prediksi tidak tersedia.'}
              </p>
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Analisis aspek" subtitle="Aspek yang terdeteksi beserta sentimen dan konteks ulasannya." />
            <CardBody>
              {result.aspects.length === 0 ? (
                <p className="text-sm text-slate-500 py-4">{result.message ?? 'Tidak ada aspek yang teridentifikasi.'}</p>
              ) : (
                <div className="space-y-3">
                  {result.aspects.map((aspect, index) => {
                    const colors = SENTIMENT_COLORS[aspect.sentiment];
                    return (
                      <div key={aspect.aspect} className="border border-slate-200 rounded-lg p-4">
                        <div className="flex items-center justify-between gap-3">
                          <div className="flex items-center gap-3">
                            <span className={`w-8 h-8 rounded-lg ${colors.bg} ${colors.text} flex items-center justify-center text-xs font-bold`}>{index + 1}</span>
                            <span className="text-sm font-semibold text-slate-800">{aspect.name}</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <SentimentBadge label={aspect.sentiment} />
                          </div>
                        </div>
                        <p className="mt-3 ml-11 text-sm text-slate-600">“{aspect.context}”</p>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Contoh rekomendasi ulasan campuran" subtitle="Gunakan contoh kalimat ini sebagai panduan. Anda juga dapat memasukkan ulasan sendiri untuk melihat sentimen keseluruhan dan sentimen pada setiap aspek." />
            <CardBody>
              <div className="space-y-2">
                {MIXED_EXAMPLES.map((example, index) => (
                  <button
                    key={example}
                    type="button"
                    onClick={() => handleExampleClick(example)}
                    className="w-full rounded-lg border border-violet-200 bg-white px-3 py-3 text-left text-sm leading-6 text-slate-700 transition hover:border-violet-400 hover:bg-violet-50"
                  >
                    <span className="mr-2 font-semibold text-violet-600">{index + 1}.</span>
                    {example}
                  </button>
                ))}
              </div>
            </CardBody>
          </Card>
        </div>
      )}
    </div>
  );
}
