import { useEffect, useState } from 'react';
import { ArrowLeft, ClipboardCheck } from 'lucide-react';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { api, type AbsaEvaluationStatus } from '@/lib/api';
import type { ViewId } from '@/App';

interface AbsaEvaluationProps {
  onNavigate: (view: ViewId) => void;
}

const DATASET_LABELS: Record<string, string> = {
  d1: 'D1 · Mendeley',
  d2: 'D2 · Tokopedia',
  d3: 'D3 · Hugging Face',
};

export function AbsaEvaluation({ onNavigate }: AbsaEvaluationProps) {
  const [statuses, setStatuses] = useState<AbsaEvaluationStatus[]>([]);
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api.absaEvaluationStatus()
      .then(data => { if (active) { setStatuses(data); setMessage(''); } })
      .catch(error => {
        if (active) setMessage(error instanceof Error ? error.message : 'Status evaluasi tidak tersedia.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  return (
    <div className="space-y-6 animate-fade-in">
      <button onClick={() => onNavigate('dashboard')} className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700">
        <ArrowLeft size={14} /> Kembali ke Dashboard
      </button>
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-600"><ClipboardCheck size={20} /></div>
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Evaluasi ABSA Manual</h1>
          <p className="mt-0.5 text-sm text-slate-500">Skor hanya tampil setelah anotasi manusia tervalidasi dan laporan cocok dengan versi CSV.</p>
        </div>
      </div>
      {loading && <p className="text-sm text-slate-500">Memuat status anotasi…</p>}
      {!loading && message && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{message}</p>}
      <div className="grid gap-4">
        {statuses.map(status => (
          <Card key={status.dataset_id}>
            <CardHeader
              title={DATASET_LABELS[status.dataset_id] ?? status.dataset_id.toUpperCase()}
              subtitle={status.template_available
                ? `${status.sample_count} sampel · ${status.annotation_row_count} keputusan aspek · ${status.complete_sample_count} sampel lengkap`
                : 'Template evaluasi belum dibuat.'}
            />
            <CardBody>
              {status.evaluation_status === 'evaluated' && status.report ? (
                <div className="grid gap-3 sm:grid-cols-3">
                  <Metric
                    title="Ekstraksi aspek"
                    rows={[
                      ['Precision', status.report.aspect_extraction?.micro?.precision],
                      ['Recall', status.report.aspect_extraction?.micro?.recall],
                      ['Micro F1', status.report.aspect_extraction?.micro?.f1],
                      ['Macro F1 (5 aspek)', status.report.aspect_extraction?.macro_over_five_aspects?.f1],
                    ]}
                    detail={`${status.report.aspect_extraction?.unit_count ?? 0} keputusan aspek`}
                  />
                  <Metric
                    title="Sentimen aspek"
                    rows={[
                      ['Macro Precision', status.report.aspect_sentiment_classification?.micro?.macro_precision],
                      ['Macro Recall', status.report.aspect_sentiment_classification?.micro?.macro_recall],
                      ['Macro F1', status.report.aspect_sentiment_classification?.micro?.macro_f1],
                    ]}
                    detail={`${status.report.aspect_sentiment_classification?.unit_count ?? 0} aspek cocok`}
                  />
                  <Metric
                    title="End-to-end ABSA"
                    rows={[
                      ['Precision', status.report.end_to_end_aspect_sentiment?.precision],
                      ['Recall', status.report.end_to_end_aspect_sentiment?.recall],
                      ['F1', status.report.end_to_end_aspect_sentiment?.f1],
                    ]}
                    detail={`${status.report.end_to_end_aspect_sentiment?.exact_aspect_and_sentiment_matches ?? 0} cocok tepat`}
                  />
                </div>
              ) : (
                <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
                  <p className="font-semibold">
                    {status.evaluation_status === 'stale'
                      ? 'Laporan kedaluwarsa: CSV berubah setelah evaluasi.'
                      : 'Belum dievaluasi dengan anotasi gold manusia.'}
                  </p>
                  {status.template_available && (
                    <>
                      <p className="mt-1">Anotasi blind sheet tanpa melihat prediksi. Isi kelima aspek per sampel; gunakan `uncertain` bila keberadaan aspek tidak dapat dipastikan.</p>
                      <code className="mt-2 block overflow-x-auto rounded bg-white p-2 text-xs">
                        python scripts/merge_absa_annotations.py --predictions data/annotations/{status.template_name} --annotations data/annotations/{status.template_name?.replace('_template.csv', '_blind_annotation_sheet.csv')} --output data/annotations/{status.dataset_id}_adjudicated.csv
                      </code>
                      <code className="mt-2 block overflow-x-auto rounded bg-white p-2 text-xs">
                        python scripts/evaluate_absa_annotations.py --dataset {status.dataset_id} --input data/annotations/{status.dataset_id}_adjudicated.csv
                      </code>
                    </>
                  )}
                  {!status.template_available && <p className="mt-1">Buat template dengan perintah `python scripts/prepare_absa_annotations.py --dataset {status.dataset_id}`.</p>}
                </div>
              )}
            </CardBody>
          </Card>
        ))}
      </div>
      <p className="text-xs text-slate-500">Distribusi batch dan sentimen keseluruhan bukan label acuan ABSA. Hasil sampling ini juga bukan estimasi prevalensi populasi.</p>
    </div>
  );
}

function Metric({
  title,
  rows,
  detail,
}: {
  title: string;
  rows: [string, number | null | undefined][];
  detail: string;
}) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      <dl className="mt-2 space-y-1">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between text-xs text-slate-600">
            <dt>{label}</dt><dd className="font-medium">{value == null ? 'Tidak tersedia' : `${(value * 100).toFixed(1)}%`}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-xs text-slate-500">{detail}</p>
    </div>
  );
}
