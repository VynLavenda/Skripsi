# Dokumentasi Implementasi Dashboard SENTIMIND

Dokumen ini menjelaskan perilaku SENTIMIND berdasarkan source code dan artefak
yang tersimpan di workspace. Fokusnya adalah implementasi yang benar-benar
dipakai aplikasi, bukan rancangan ideal atau klaim performa yang belum diuji.
Pemeriksaan dokumentasi ini bersifat read-only: tidak ada kode, dataset, model,
atau notebook yang dijalankan ulang atau dimodifikasi.

## 1. Gambaran sistem dan sumber bukti

SENTIMIND terdiri dari frontend React/TypeScript dan backend Python/FastAPI.
Frontend menampilkan informasi dataset, hasil eksperimen yang disimpan, analisis
aspek, dan antarmuka Analyzer. Backend membaca dataset dan artefak model lokal,
menyediakan API, serta menulis hasil pemrosesan batch ke file. Frontend tidak
menghitung ulang metrik eksperimen dari notebook dan tidak mempunyai fallback
angka eksperimen buatan; bila API atau datanya tidak tersedia, UI menampilkan
status yang tidak tersedia atau pesan kesalahan.

Sumber implementasi utama:

- [App.tsx](./src/App.tsx) — state halaman dan tema.
- [Sidebar.tsx](./src/components/Sidebar.tsx) — navigasi dan kontrol tema.
- [Dashboard.tsx](./src/components/views/Dashboard.tsx) — Research Dashboard,
  skenario eksperimen, lima aspek, dan akses Analyzer.
- [DatasetDetail.tsx](./src/components/views/DatasetDetail.tsx) — halaman
  Dataset, tabel data, hasil eksperimen, dan Word Cloud.
- [Comparison.tsx](./src/components/views/Comparison.tsx) — Model Comparison.
- [Improvement.tsx](./src/components/views/Improvement.tsx) — analisis aspek
  dan co-occurrence.
- [Analyzer.tsx](./src/components/views/Analyzer.tsx) — input dan hasil
  analisis ulasan.
- [api.ts](./src/lib/api.ts) dan [types/index.ts](./src/types/index.ts) —
  kontrak API frontend dan tipe payload.
- [routes.py](./backend/app/api/routes.py) — endpoint FastAPI.
- Service utama backend: [dataset_service.py](./backend/app/services/dataset_service.py),
  [experiment_service.py](./backend/app/services/experiment_service.py),
  [analytics_service.py](./backend/app/services/analytics_service.py),
  [wordcloud_service.py](./backend/app/services/wordcloud_service.py),
  [sentiment_engine.py](./backend/app/services/sentiment_engine.py),
  [analysis_service.py](./backend/app/services/analysis_service.py),
  [absa_engine.py](./backend/app/services/absa_engine.py), dan
  [batch_service.py](./backend/app/services/batch_service.py).

## 2. Struktur aplikasi dan navigasi

`App.tsx` mengendalikan lima halaman utama melalui state `ViewId`; aplikasi
tidak memakai router URL untuk berpindah halaman. Navigasi yang tersedia di
sidebar adalah Research Dashboard, Dataset, Model Comparison, Aspect
Improvement Analysis, dan Analyzer.
Memilih Dataset juga membawa ID dataset yang dipilih; halaman Dataset memakai
D1 sebagai pilihan awal.

Sidebar tetap berada di sisi layar. Pada desktop, sidebar dapat diciutkan.
Daftar navigasi mempunyai area scroll sendiri sehingga menu tetap dapat
dijangkau ketika tinggi jendela terbatas. Pada layar kecil, navigasi tampil
melalui kontrol menu mobile. Status halaman aktif ditentukan oleh state
aplikasi.

Komponen [AbsaEvaluation.tsx](./src/components/views/AbsaEvaluation.tsx)
tersedia di source, tetapi tidak dipasang pada `App.tsx` dan tidak menjadi
halaman keenam di navigasi utama. Endpoint status evaluasinya tetap tersedia di
backend; ketersediaan endpoint tidak berarti halaman tersebut dapat dibuka
melalui menu saat ini.

## 3. Halaman Research Dashboard

Research Dashboard berfungsi sebagai pengantar penelitian dan pintu masuk ke
fitur analisis. Halaman ini tidak lagi memuat kartu jumlah dataset, baris,
ulasan, atau aspek, Status Dataset, maupun distribusi label sentimen. Informasi
karakteristik dan distribusi dataset ada pada halaman Dataset.

### Skenario Eksperimen

Tiga skenario ditampilkan dalam satu kolom vertikal dengan urutan A, B, lalu C.
Setiap kartu memakai lebar penuh kontainer dan dipisahkan jarak yang konsisten;
tabel lebar di dalam kartu tetap dapat digulir secara horizontal. Nama,
konfigurasi, dan ringkasan nilai evaluasi berasal dari konstanta yang sudah ada
pada `Dashboard.tsx`; nilainya tidak dimuat atau dihitung ulang ketika halaman
dibuka.
Skenario A membandingkan Logistic Regression, Logistic Regression Tuned/PRLR,
Linear SVM, LSTM, dan BiLSTM di D1, D2, serta D3. Konfigurasi class weight
Linear SVM mengikuti catatan penelitian: balanced pada D1 dan D2, default pada
D3.

#### Skenario A — perbandingan model di tiga dataset

Tujuannya membandingkan lima model pada D1 Mendeley, D2 Tokopedia, dan D3
Hugging Face. Nilai ditampilkan sebagai Accuracy dan Macro F1-score.

| Model | D1 Accuracy | D1 Macro F1 | D2 Accuracy | D2 Macro F1 | D3 Accuracy | D3 Macro F1 |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 82,54% | 74,83% | 94,62% | 53,22% | 95,38% | 95,01% |
| Logistic Regression Tuned (PRLR) | 82,18% | 74,54% | 94,25% | 52,62% | 94,74% | 94,29% |
| Linear SVM | 84,68% | 76,02% | 97,48% | 57,67% | 97,24% | 97,01% |
| LSTM | 82,18% | 73,89% | 95,09% | 52,17% | 94,74% | 94,10% |
| BiLSTM | 81,78% | 73,80% | 94,24% | 51,27% | 95,58% | 95,17% |

#### Skenario B — pengaruh class weight Linear SVM

Tujuannya membandingkan class weight pada Linear SVM untuk D2 · Tokopedia.

| Konfigurasi | Accuracy | Macro F1-score |
|---|---:|---:|
| Linear SVM — Class Weight None | 97,85% | 52,08% |
| Linear SVM — Class Weight Balanced | 97,48% | 57,67% |

#### Skenario C — representasi XLM-R pada D1

Tujuannya membandingkan empat classifier dengan representasi XLM-R pada D1 ·
Mendeley.

| Kombinasi model | Accuracy | Macro F1-score |
|---|---:|---:|
| XLM-R + Logistic Regression | 85,50% | 78,26% |
| XLM-R + Linear SVM (balanced) | 87,63% | 79,86% |
| XLM-R + LSTM | 83,47% | 75,37% |
| XLM-R + BiLSTM | 83,41% | 75,65% |

Kartu C mencatat peringatan konvergensi pada Logistic Regression + XLM-R.
Varian XLM-R + Linear SVM tanpa class weight memiliki hasil tambahan 88,17%
Accuracy dan 80,02% Macro F1-score, tetapi hanya ditampilkan sebagai catatan,
bukan baris tabel utama skenario. Skenario B membandingkan Linear SVM pada D2
dengan class weight None dan Balanced; Skenario C membandingkan empat
kombinasi XLM-R dengan Logistic Regression, Linear SVM balanced, LSTM, dan
BiLSTM pada D1.

### Aspek dan akses Analyzer

Dashboard menampilkan aspek Produk, Harga, Pengiriman, Seller, dan Kemasan
beserta contoh kata yang sudah tercatat di komponen. Penjelasan ringkas
menerangkan bahwa analisis aspek mengidentifikasi bagian ulasan dan sentimennya
per aspek, tidak hanya satu label keseluruhan. Tombol **Mulai analisis ulasan**
mengarahkan pengguna ke Analyzer; implementasi Analyzer sendiri tidak berubah.

## 4. Halaman Dataset

Halaman Dataset mendukung pilihan semua dataset atau D1, D2, dan D3. Untuk
pilihan Semua Dataset, setiap dataset memiliki panel tersendiri berisi nama,
sumber, status file, kolom ulasan, ketersediaan kolom label, jumlah baris,
jumlah model yang statusnya tersedia, jumlah ulasan yang dianalisis jika ada,
daftar kolom, dan distribusi label sentimen sumber. Panel dataset tunggal
menampilkan informasi tersebut bersama nilai teks/label kosong, status analisis,
dan distribusi label sumber.

Status dan distribusi menggunakan `GET /datasets`, `GET /models`, dan
`GET /analytics/{dataset_id}`. Angka distribusi berasal dari
`source_label_distribution` yang diberikan backend, bukan dari prediksi Analyzer
atau angka statis. Jika label, file, atau ringkasan batch tidak tersedia, UI
menunjukkan status tersebut; tidak ada data dummy. Tampilan distribusi gabungan
dan pemilihan sentimen tetap tersedia untuk membuka contoh ulasan sumber.

### Tabel Raw Data

Panel Raw Data mempertahankan seluruh kolom dan nilai asli untuk setiap struktur
dataset D1, D2, dan D3. Kontainer tabel memiliki scroll horizontal dan vertikal;
tabel memakai layout fixed dengan lebar yang konsisten per kolom. Teks sel
dibungkus, sementara isi panjang mempunyai area scroll vertikal dengan tinggi
maksimum, sehingga isi tidak mendorong kolom lain dan tetap dapat dibaca tanpa
dipotong. Header sticky tetap sejajar dengan kolom saat kontainer digulir.

Pemuatan bertahap tetap mengambil 500 baris per permintaan dan menyediakan
tombol **Muat 500 baris berikutnya**. Nilai sel tidak diubah atau dibatasi oleh
perbaikan tampilan. Endpoint backend menerima `offset` dan `limit`, dengan
batas `limit` maksimum 1.000.

Nama kolom teks dan label dikonfigurasi di backend:

| ID | Nama yang ditampilkan | Kolom teks | Kolom label |
|---|---|---|---|
| D1 | Mendeley Data Customer Review Indonesia | `reviewContent` | `sentiment_label` |
| D2 | Tokopedia Product Reviews 2019 | `review_text` | `sentiment_label` |
| D3 | AIbnuHibban/e-commerce-sentiment-bahasa-indonesia | `comment` | `sentiment` |

Panel distribusi label memakai label sumber, bukan prediksi Analyzer. Pemilihan
sentimen dapat meminta contoh ulasan dari dataset sumber. Tabel hasil eksperimen
memuat metrik dan confusion matrix yang disimpan di data eksperimen. Nilai yang
hilang ditampilkan sebagai “Tidak tersedia”, bukan diisi dengan angka
perkiraan.

Word Cloud mengambil teks mentah dari dataset. Backend menormalisasi teks
dengan Unicode NFKD/ASCII, huruf kecil, pemisahan token, serta pembuangan
stopword; tidak ada stemming. Maksimum 15 kata ditampilkan untuk setiap grup
kata. Jika label sumber tersedia, kata dapat dikelompokkan menurut label
sentimen sumber. Kelompok ini bukan prediksi model.

Negasi tidak diperlakukan seragam oleh stopword: tes backend memastikan kata
`tidak` dipertahankan, tetapi `gak` berada di daftar stopword dan dihapus.
Karena itu, Word Cloud tidak boleh ditafsirkan sebagai representasi polaritas
yang menjaga semua bentuk negasi.

## 5. Halaman Model Comparison

Model Comparison mengambil daftar hasil dari `GET /experiments`. Filter dataset
dan metrik tetap tersedia, dengan filter model multi-pilihan yang baru.
Pilihan model diturunkan dari `model_id` dan `model_name` pada hasil eksperimen
yang benar-benar dikembalikan API, dibatasi oleh dataset aktif. Karena itu model
atau konfigurasi (termasuk variasi class weighting dan XLM-R) yang tidak punya
hasil pada dataset terpilih tidak ditampilkan sebagai opsi berisi skor.

**Pilih semua** memilih model yang tersedia untuk cakupan dataset yang aktif;
**Hapus pilihan** mengosongkan filter model. Grafik hanya menggambar
kombinasi model, dataset, dan metrik yang memiliki baris hasil. Filter model
dan dataset juga membatasi baris tabel serta model yang dapat membuka confusion
matrix; pilihan metrik menentukan kolom nilai tabel dan seri grafik. Bila
semua model dihapus, grafik dan tabel menampilkan pesan kondisi kosong dan
confusion matrix tidak ditampilkan.

Grafik bar horizontal dibangun dengan elemen DOM/CSS, bukan library chart
eksternal. Nilai dari dataset berbeda tidak dirata-ratakan menjadi satu skor
pemenang lintas dataset.

Metrik yang disediakan payload mencakup Accuracy, Precision, Recall, dan Macro
F1. Confusion matrix menggunakan urutan kelas Negative, Neutral, Positive.
Komponen halaman membaca matriks yang tertanam pada setiap hasil eksperimen.
Ada endpoint confusion matrix terpisah di backend, tetapi halaman saat ini
tidak memanggilnya.

## 6. Halaman Aspect Improvement Analysis

Halaman Improvement merangkum distribusi sentimen per aspek dari hasil batch.
Pengguna dapat melihat satu dataset atau gabungan D1–D3. Jumlah dan persentase
sentimen aspek berasal dari mention aspek, sehingga bukan distribusi sentimen
keseluruhan ulasan dan bukan metrik kualitas model.

Matriks co-occurrence berasal dari `aspect_results.csv`. Backend
mengelompokkan aspek berdasarkan `review_id`, menghilangkan aspek duplikat
dalam satu ulasan, lalu menghitung pasangan aspek unik per ulasan. Untuk
permintaan seluruh dataset, ID dataset disertakan untuk mencegah benturan ID
ulasan antar dataset. Setiap sel menghitung jumlah ulasan dengan pasangan
tersebut; persentase memakai jumlah ulasan dengan setidaknya satu aspek
sebagai denominator, bukan jumlah baris ekstraksi aspek. Satu ulasan dengan
beberapa aspek dapat berkontribusi pada lebih dari satu pasangan.

## 7. Halaman Analyzer

Analyzer menerima teks ulasan dengan panjang maksimum 5.000 karakter. Frontend
mengirim teks ke `POST /analyze`; halaman tidak meminta pengguna memilih
dataset atau model. API menjalankan model-model yang tersedia, menampilkan
label sentimen keseluruhan dan aspek yang terdeteksi beserta sentimennya.
Confidence model tidak ditampilkan dan tidak dipakai untuk menentukan suara
ensemble.

Aspek terbatas pada lima kategori SENTIMIND: produk, harga, pengiriman, seller,
dan kemasan. `absa_engine.py` mendeteksi aspek melalui pola/kata kunci dan
pemisahan klausa. Sentimen aspek memakai lexicon: kata positif/negatif,
negator dalam jendela tiga token, intensifier/downtoner, serta ambang skor
untuk positif, netral, atau negatif. Aspek yang tidak terdeteksi tidak
ditampilkan; hal itu bukan bukti bahwa aspek tersebut pasti tidak ada dalam
ulasan.

Prediksi sentimen keseluruhan menggunakan hard voting bertingkat:

1. Model yang tersedia memberikan suara di dalam grup dataset masing-masing.
2. Setiap grup dataset yang menghasilkan pemenang memberikan satu suara pada
   keputusan akhir, sehingga grup dataset tidak berbobot menurut banyaknya
   model.
3. Confidence model tidak mengubah bobot suara. Tie pada suatu grup tidak
   menghasilkan suara grup; tie akhir menghasilkan `undetermined`.
4. Lexicon fallback dipakai bila tidak ada prediksi model yang berhasil sama
   sekali. Tie yang sudah memiliki prediksi bukan alasan untuk mengganti hasil
   dengan lexicon.

Untuk sentimen per aspek, Analyzer menjalankan klasifikasi pada konteks aspek.
Jika tidak ada aspek terdeteksi, UI menyatakan kondisi tersebut dan tidak
mengarang baris sentimen aspek. Contoh ulasan yang ditampilkan setelah analisis
adalah contoh statis yang sama dengan daftar contoh sebelum analisis, bukan
rekomendasi yang dibuat dari teks pengguna.

## 8. Data, batch, dan alur API

Secara default backend membaca CSV sumber D1–D3 dari direktori penelitian di
luar repo aplikasi. Path dapat dioverride melalui `SENTIMIND_D1_PATH`,
`SENTIMIND_D2_PATH`, dan `SENTIMIND_D3_PATH`. Contoh nilai path ada di
[backend/.env.example](./backend/.env.example). Frontend menggunakan
`VITE_API_BASE_URL`, dengan contoh nilai di [.env.example](./.env.example).
Hasil batch disimpan di `backend/data/processed`; data metrik eksperimen
tersimpan di `backend/data/experiment_metrics.json`.

Endpoint utama dan pemakai UI:

| Endpoint | Fungsi | Pemakai utama |
|---|---|---|
| `GET /api/health` | Status backend | Pemeriksaan layanan |
| `GET /api/datasets` | Registry, status file, kolom dan ringkasan dataset | Dataset |
| `GET /api/models` | Registry dan status ketersediaan model | Dataset |
| `GET /api/experiments` | Metrik eksperimen tersimpan | Dataset, Model Comparison |
| `GET /api/analytics/{dataset_id}` | Ringkasan batch dan distribusi label sumber | Dataset, Aspect Improvement Analysis |
| `GET /api/analytics/aspect-cooccurrences` | Matriks pasangan aspek | Improvement |
| `GET /api/datasets/raw` | Baris CSV mentah ber-offset | Dataset |
| `GET /api/datasets/reviews` | Contoh ulasan menurut label sumber | Dataset |
| `GET /api/datasets/wordcloud` | Frekuensi kata sumber | Dataset |
| `POST /api/analyze` | Analisis teks pengguna | Analyzer |
| `GET /api/experiments/confusion-matrix` | Confusion matrix dari hasil pemrosesan batch | Tidak dipanggil halaman utama saat ini |
| `POST /api/batch/run`, `GET /api/batch/status/{job_id}` | Memulai dan memeriksa batch | Tidak ada kontrol pemanggil pada lima halaman utama |
| `GET /api/absa-evaluation/status` | Status bahan evaluasi ABSA | Tidak ada halaman evaluasi di navigasi utama |

Batch mempunyai mode `lexicon_baseline` dan `model_based`. Pada baseline,
sentimen keseluruhan memakai label sumber bila tersedia dan lexicon bila tidak;
sentimen aspek tetap dihitung oleh pipeline aspek. Mode `model_based` memakai
model yang dipilih untuk sentimen keseluruhan dan klasifikasi konteks aspek.
Proses batch menulis ringkasan, hasil ulasan, hasil aspek, error, dan metadata.
Job batch dikelola sebagai status proses di backend; kelima halaman utama tidak
menyediakan tombol untuk menjalankannya.

Ringkasan tersimpan yang dibaca saat dokumentasi ini mencatat
`method: lexicon_baseline` pada ketiga dataset. Semua ringkasan menyatakan
label sumber tersedia. Karena itu, distribusi sentimen keseluruhan batch saat
ini terutama mencerminkan label sumber pada baris yang diproses, bukan output
Analyzer.

## 9. Registry model dan asal hasil eksperimen

Registry backend mencakup 11 model D1, 6 model D2, dan 5 model D3 (22 entri
secara keseluruhan). `GET /models` melaporkan ketersediaan artefak dan
dependensi; angka model tersedia bukan hasil pengukuran akurasi. Backend
memuat artefak saat diperlukan dan menyimpan objek model dalam cache. Backend
README mencatat smoke check inferensi lokal terhadap 22 artefak; smoke check
tersebut memeriksa pemuatan/inferensi, bukan membuktikan kualitas atau
validitas ilmiah model.

Untuk representasi XLM-R pada D1, implementasi model tradisional menggunakan
representasi XLM-R yang dipooling dan menggabungkannya dengan TF-IDF. Model
deep learning menerima representasi XLM-R sebagai input sequence untuk LSTM
atau BiLSTM. Model Analyzer memuat artefak tersimpan; Analyzer bukan proses
pelatihan ulang model-model penelitian.

Asal metrik eksperimen yang dipakai Dataset dan Model Comparison:

1. Notebook penelitian menyimpan output evaluasi.
2. [extract_experiment_metrics.py](./backend/scripts/extract_experiment_metrics.py)
   membaca tabel Accuracy/Macro F1 dan output confusion matrix dari cell
   notebook yang tersimpan.
3. Hasil ekstraksi dicatat dalam
   [experiment_metrics.json](./backend/data/experiment_metrics.json) bersama
   ID/nama model, dataset, tahap eksperimen, notebook sumber, indeks cell,
   execution count, dan confusion matrix bila ditemukan.
4. `GET /experiments` menyajikan JSON tersebut ke frontend.

Sumber notebook yang direferensikan adalah
[MendeleyDataset.ipynb](<../Skripsi_Code/Eksekusi/Code/uji coba dataset/dataset/MendeleyDataset.ipynb>),
[TokopediaDataset.ipynb](<../Skripsi_Code/Eksekusi/Code/uji coba dataset/dataset/TokopediaDataset.ipynb>),
dan
[HuggingFaceDataset.ipynb](<../Skripsi_Code/Eksekusi/Code/uji coba dataset/dataset/HuggingFaceDataset.ipynb>).
Notebook tidak dibuka ulang atau dijalankan dalam pekerjaan dokumentasi ini.

Terdapat dua catatan provenance yang perlu dipertahankan:

- JSON saat ini berisi 22 hasil: D1 memiliki 11, D2 memiliki 6, dan D3
  memiliki 5. D1 menandai hasil Logistic Regression Tuned dan SVM tanpa class
  weight sebagai `earlier_comparison`; UI Model Comparison tidak menampilkan
  `experiment_stage`. Jangan menganggap seluruh baris D1 berasal dari satu
  tabel final yang sama.
- Accuracy dan Macro F1 dibaca dari tabel evaluasi notebook oleh extractor.
  Nilai Precision dan Recall diisi melalui konstanta
  `NOTEBOOK_MODEL_METRICS` pada extractor, bukan diekstrak dari tabel yang sama
  saat script dijalankan. Kolom JSON/UI juga tidak menyatakan averaging scope
  Precision/Recall. Karena itu, asal-usul dua metrik tersebut lebih terbatas
  daripada Accuracy/Macro F1.
- Metadata eksperimen tidak mencatat versi/path dataset pelatihan, jumlah
  sampel evaluasi, tanggal eksperimen, konfigurasi preprocessing lengkap, atau
  lokasi artefak eksperimen. Metadata cell dan notebook membantu melacak sumber
  output, tetapi tidak cukup untuk menyimpulkan bahwa eksperimen memakai CSV
  mentah yang saat ini dipasang pada backend.

Confusion matrix pada Dataset dan Model Comparison adalah matriks yang tertanam
pada JSON eksperimen dari output notebook. Endpoint confusion matrix terpisah
memiliki semantik berbeda: ia membaca hasil pemrosesan batch dan label sumber
yang cocok. Endpoint tersebut tidak mengganti matriks eksperimen di layar.

## 10. Tampilan, tema, dan teknologi

### Light Mode, Dark Mode, dan grafik

Tema diatur oleh `App.tsx`, disimpan pada localStorage dengan key
`sentimind-theme`, dan diterapkan melalui class `dark`/`light` pada elemen
root. [index.css](./src/index.css) melakukan penyesuaian warna untuk tema gelap;
layout dan warna utama juga menggunakan utility Tailwind. Deklarasi CSS
`--font-sans` mengatur font, sedangkan sebagian besar warna bukan satu set
CSS custom properties terpusat.

Kartu, tabel, status, dan sebagian besar latar/teks mengikuti kelas tema.
Grafik pada halaman utama dibuat dengan elemen HTML/CSS atau SVG dan warna
sentimen/dataset yang ditentukan di [colors.ts](./src/lib/colors.ts). Tidak
terdapat dependency chart pihak ketiga pada package frontend. Beberapa warna
aksen atau nilai warna SVG ditulis langsung, sehingga tidak semua elemen
beradaptasi dengan cara yang sama seperti kelas slate; untuk memeriksa
kontrasnya, tampilan kedua tema tetap perlu dilihat secara visual.

### Teknologi yang tampak pada manifest dan source

| Lapisan | Teknologi | Penggunaan |
|---|---|---|
| Frontend | React, TypeScript, Vite | Aplikasi single-page dan build frontend |
| UI | Tailwind CSS, CSS khusus, lucide-react | Layout, tema, ikon |
| Visualisasi | Elemen DOM/CSS dan SVG buatan aplikasi | Bar, distribusi, matriks, dan Word Cloud |
| Backend | Python, FastAPI, Pydantic, Uvicorn | API dan validasi request |
| Data | pandas, NumPy | CSV, ringkasan, dan transformasi |
| Model tradisional | scikit-learn, joblib, SciPy | Vectorizer, classifier, dan artefak tersimpan |
| Deep learning/NLP | TensorFlow/Keras, PyTorch, Transformers, safetensors | Artefak LSTM/BiLSTM dan XLM-R |
| Konfigurasi | python-dotenv | Path dataset dan konfigurasi runtime |
| Pengujian backend | unittest/pytest dan httpx sesuai test/dependency | Test service dan API |

Manifest frontend ada di [package.json](./package.json), konfigurasi backend di
[requirements.txt](./backend/requirements.txt), dan instruksi backend di
[backend/README.md](./backend/README.md). CORS contoh mengizinkan frontend pada
`localhost:5173` dan `127.0.0.1:5173`; URL API frontend default adalah
`http://127.0.0.1:8000/api`.

## 11. Batasan dan interpretasi hasil

1. **Metrik eksperimen** mengukur klasifikasi sentimen keseluruhan, bukan
   ekstraksi aspek atau evaluasi ABSA. Hasil notebook tersimpan berbeda tujuan
   dari ringkasan batch dan prediksi interaktif Analyzer.
2. **Research Dashboard dan endpoint memakai sumber berbeda.** Kartu skenario
   serta nilai ringkasannya merupakan konfigurasi tampilan yang sudah tersedia;
   Model Comparison memakai `experiment_metrics.json`; status dan distribusi
   dataset dimuat dari backend; Analyzer menjalankan model tersimpan pada teks
   input. Perubahan tampilan tidak mengubah hasil eksperimen.
3. **Label sumber bukan prediksi.** Distribusi label awal dapat berbeda dari
   distribusi batch, terutama saat ada baris kosong atau sumber label tidak
   tersedia.
4. **Aspek berbasis aturan.** Hasil ekstraksi aspek dan sentimen aspek tidak
   boleh diperlakukan sebagai anotasi gold manusia atau bukti performa ABSA.
5. **Status evaluasi manusia belum tervalidasi.** Bahan anotasi v2 untuk D1,
   D2, dan D3 masih `pending`; tidak ditemukan gold lengkap/adjudikasi atau
   laporan skor yang sah. Audit tersimpan di
   [ABSA_EVALUATION_AUDIT_2026-10-27.md](./backend/data/annotations/evaluations/ABSA_EVALUATION_AUDIT_2026-10-27.md)
   menyatakan ekstraksi aspek, sentimen aspek, dan end-to-end masih
   `not_evaluated`. Template prediksi, rating, label sumber, dan output batch
   bukan pengganti anotasi manusia.
6. **Word Cloud** memakai frekuensi token teks mentah, bukan sentimen hasil
   model. Beberapa negasi dihapus sebagai stopword.
7. **Keterbatasan analisis lintas dataset.** Ensemble memberi satu suara per
   grup dataset, tetapi belum ada evaluasi terpisah yang membuktikan performa
   generalisasi ensemble. Nilai dari dataset berbeda tidak boleh dijadikan
   ranking tunggal tanpa rancangan evaluasi yang sesuai.

## Kesimpulan

Implementasi SENTIMIND memisahkan tiga jenis keluaran yang mudah tertukar:
metrik eksperimen yang berasal dari output notebook tersimpan, ringkasan batch
yang berasal dari dataset dan file hasil proses, serta prediksi Analyzer yang
dihasilkan untuk teks baru. Research Dashboard memperkenalkan skenario
eksperimen dan aspek SENTIMIND serta menyediakan akses Analyzer. Halaman Dataset
menampilkan status dan distribusi sumber per dataset, tabel Raw Data yang dapat
digulir, hasil model, dan Word Cloud. Model Comparison menyelaraskan grafik,
tabel, serta confusion matrix dengan filter dataset, model, dan metrik.
Aspect Improvement Analysis dan Analyzer tetap menjalankan fungsi yang sudah
ada.

Interpretasi akademik sebaiknya tetap membedakan sumber label, prediksi model,
heuristik aspek, serta anotasi manusia. Pada kondisi artefak yang diperiksa,
evaluasi ABSA berbasis gold manusia belum tersedia sehingga tidak ada skor
ABSA yang dapat diklaim.
