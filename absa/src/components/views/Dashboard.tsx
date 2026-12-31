import { ArrowRight, FlaskConical, Layers, Sparkles } from 'lucide-react';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import type { ViewId } from '@/App';

interface DashboardProps {
  onNavigate: (view: ViewId, datasetId?: string) => void;
}

const ASPECTS = [
  { name: 'Produk', examples: 'barang, produk, kualitas, ukuran, warna' },
  { name: 'Harga', examples: 'harga, murah, mahal, diskon, terjangkau' },
  { name: 'Pengiriman', examples: 'kirim, kurir, paket, sampai, terlambat' },
  { name: 'Seller', examples: 'penjual, seller, toko, admin, respons' },
  { name: 'Kemasan', examples: 'kemasan, bungkus, packing, bubble wrap, kardus' },
];

const EXPERIMENT_SCENARIOS = [
  {
    name: 'Skenario A',
    title: 'Perbandingan model pada tiga dataset',
    purpose: 'Membandingkan kinerja model klasifikasi sentimen pada masing-masing dataset penelitian.',
    datasets: [
      {
        name: 'D1 · Mendeley',
        models: ['Logistic Regression', 'Logistic Regression Tuned (PRLR)', 'Linear SVM', 'LSTM', 'BiLSTM'],
      },
      {
        name: 'D2 · Tokopedia',
        models: ['Logistic Regression', 'Logistic Regression Tuned (PRLR)', 'Linear SVM', 'LSTM', 'BiLSTM'],
      },
      {
        name: 'D3 · Hugging Face',
        models: ['Logistic Regression', 'Logistic Regression Tuned (PRLR)', 'Linear SVM', 'LSTM', 'BiLSTM'],
      },
    ],
    note: 'Konfigurasi class_weight pada Linear SVM mengikuti notebook: balanced pada D1 dan D2, default pada D3.',
    resultTable: {
      minWidth: 'min-w-[780px]',
      headers: ['Model', 'D1 Accuracy', 'D1 Macro F1-score', 'D2 Accuracy', 'D2 Macro F1-score', 'D3 Accuracy', 'D3 Macro F1-score'],
      rows: [
        ['Logistic Regression', '82,54%', '74,83%', '94,62%', '53,22%', '95,38%', '95,01%'],
        ['Logistic Regression Tuned (PRLR)', '82,18%', '74,54%', '94,25%', '52,62%', '94,74%', '94,29%'],
        ['Linear SVM', '84,68%', '76,02%', '97,48%', '57,67%', '97,24%', '97,01%'],
        ['LSTM', '82,18%', '73,89%', '95,09%', '52,17%', '94,74%', '94,10%'],
        ['BiLSTM', '81,78%', '73,80%', '94,24%', '51,27%', '95,58%', '95,17%'],
      ],
    },
  },
  {
    name: 'Skenario B',
    title: 'Pengaruh class weight pada Linear SVM',
    purpose: 'Menguji perbedaan konfigurasi penyeimbangan kelas pada Linear SVM.',
    datasets: [
      {
        name: 'D2 · Tokopedia',
        models: ['Linear SVM — Class Weight None', 'Linear SVM — Class Weight Balanced'],
      },
    ],
    resultTable: {
      minWidth: 'min-w-[420px]',
      headers: ['Konfigurasi', 'Accuracy', 'Macro F1-score'],
      rows: [
        ['Linear SVM — Class Weight None', '97,85%', '52,08%'],
        ['Linear SVM — Class Weight Balanced', '97,48%', '57,67%'],
      ],
    },
  },
  {
    name: 'Skenario C',
    title: 'Kombinasi XLM-R dan model klasifikasi',
    purpose: 'Menguji penggunaan representasi XLM-R bersama model tradisional dan deep learning.',
    datasets: [
      {
        name: 'D1 · Mendeley',
        models: ['XLM-R + Logistic Regression', 'XLM-R + Linear SVM (balanced)', 'XLM-R + LSTM', 'XLM-R + BiLSTM'],
      },
    ],
    note: 'Logistic Regression dan Linear SVM memakai gabungan fitur TF-IDF dan embedding XLM-R. LSTM dan BiLSTM menggabungkan representasi teks dengan embedding XLM-R.',
    resultNote: 'Output Logistic Regression + XLM-R memiliki peringatan konvergensi. Linear SVM tanpa class weight (88,17% Accuracy; 80,02% Macro F1-score) adalah varian tambahan dan tidak termasuk tabel utama.',
    resultTable: {
      minWidth: 'min-w-[460px]',
      headers: ['Kombinasi Model', 'Accuracy', 'Macro F1-score'],
      rows: [
        ['XLM-R + Logistic Regression', '85,50%', '78,26%'],
        ['XLM-R + Linear SVM (balanced)', '87,63%', '79,86%'],
        ['XLM-R + LSTM', '83,47%', '75,37%'],
        ['XLM-R + BiLSTM', '83,41%', '75,65%'],
      ],
    },
  },
];

export function Dashboard({ onNavigate }: DashboardProps) {
  return (
    <div className="space-y-6 animate-fade-in">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-blue-600">SENTIMIND · Sentiment Research</p>
        <h1 className="mt-1 text-2xl font-bold text-slate-800">Research Dashboard</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
          Pengantar rancangan eksperimen dan analisis aspek dalam penelitian, serta akses langsung untuk mencoba analisis ulasan.
        </p>
      </header>

      <Card>
        <CardHeader
          title="Skenario eksperimen"
          subtitle="Rancangan dan hasil yang tercatat untuk eksperimen SENTIMIND."
          icon={<FlaskConical size={18} />}
        />
        <CardBody>
          <div className="flex flex-col gap-6">
            {EXPERIMENT_SCENARIOS.map(scenario => (
              <section key={scenario.name} className="w-full min-w-0 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-700">{scenario.name}</p>
                <h3 className="mt-1 text-sm font-semibold text-slate-800">{scenario.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-500">{scenario.purpose}</p>
                <div className="mt-4 space-y-3">
                  {scenario.datasets.map(dataset => (
                    <div key={dataset.name}>
                      <h4 className="text-xs font-semibold text-slate-700">{dataset.name}</h4>
                      <ul className="mt-2 flex flex-wrap gap-2">
                        {dataset.models.map(model => (
                          <li key={model} className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-600">
                            {model}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
                {scenario.note && (
                  <p className="mt-4 border-t border-slate-200 pt-3 text-[11px] leading-relaxed text-slate-500">{scenario.note}</p>
                )}
                <div className="mt-4">
                  <h4 className="text-xs font-semibold text-slate-700">Hasil evaluasi tersimpan</h4>
                  <div className="mt-2 max-w-full overflow-x-auto rounded-lg border border-slate-200">
                    <table aria-label={`${scenario.name} — hasil evaluasi`} className={`w-full ${scenario.resultTable.minWidth} text-xs`}>
                      <thead className="bg-slate-100 text-slate-600">
                        <tr>
                          {scenario.resultTable.headers.map((header, index) => (
                            <th key={header} scope="col" className={`whitespace-nowrap px-3 py-2 font-semibold ${index === 0 ? 'text-left' : 'text-right'}`}>
                              {header}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200">
                        {scenario.resultTable.rows.map(row => (
                          <tr key={row[0]}>
                            <th scope="row" className="whitespace-nowrap px-3 py-2 text-left font-medium text-slate-700">{row[0]}</th>
                            {row.slice(1).map((value, index) => (
                              <td key={`${row[0]}-${index}`} className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-slate-600">{value}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
                {scenario.resultNote && (
                  <p className="mt-3 border-l-2 border-amber-400 pl-3 text-[11px] leading-relaxed text-slate-500">{scenario.resultNote}</p>
                )}
              </section>
            ))}
          </div>
        </CardBody>
      </Card>

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader title="Aspek yang digunakan" subtitle="Lima kategori aspek yang dianalisis SENTIMIND." icon={<Layers size={18} />} />
          <CardBody>
            <p className="mb-4 text-sm leading-6 text-slate-500">
              Analisis aspek membantu mengidentifikasi bagian ulasan yang dibicarakan dan mengelompokkan sentimennya per aspek, bukan hanya memberi satu label untuk seluruh ulasan.
            </p>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {ASPECTS.map(aspect => (
                <div key={aspect.name} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <h3 className="text-sm font-semibold text-slate-700">{aspect.name}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">{aspect.examples}</p>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>

        <Card className="flex flex-col">
          <CardHeader title="Coba Analyzer" subtitle="Masukkan ulasan untuk melihat hasil analisis sentimen dan aspek." icon={<Sparkles size={18} />} />
          <CardBody className="flex flex-1 flex-col items-start justify-between gap-5">
            <p className="text-sm leading-6 text-slate-500">
              Analyzer memproses teks ulasan yang Anda masukkan dan menampilkan sentimen keseluruhan beserta aspek yang terdeteksi.
            </p>
            <button
              type="button"
              onClick={() => onNavigate('analyzer')}
              className="inline-flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-violet-700"
            >
              Mulai analisis ulasan <ArrowRight size={16} />
            </button>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
