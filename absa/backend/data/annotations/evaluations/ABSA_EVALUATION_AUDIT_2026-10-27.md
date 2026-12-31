# Audit evaluasi ABSA SENTIMIND — 2026-10-27

## Kesimpulan

Evaluasi ABSA berbasis gold manusia **belum dapat dijalankan**. Pencarian
workspace menemukan template prediksi dan blind sheet v1/v2, tetapi tidak
menemukan blind sheet yang sudah diisi atau file adjudikasi. Blind sheet v2
terbaru pada ketiga dataset masih `pending` pada seluruh baris. Tidak ada
anotasi gold yang valid, sehingga evaluator tidak menghitung precision,
recall, F1, Macro F1, accuracy, atau confusion matrix untuk dataset/aspek mana
pun.

Template, prediksi, label sentimen keseluruhan, rating, dan keluaran batch
tidak diperlakukan sebagai anotasi manusia. Tidak ada label yang dibuat atau
diisi otomatis. Dataset mentah, model, serta anotasi/candidate terdahulu tidak
diubah.

## File terbaru yang ditemukan dan diaudit

Versi v2 adalah pasangan template/blind sheet bernomor tertinggi yang
ditemukan melalui pencarian workspace; file hasil anotasi/adjudikasi untuk
D1, D2, atau D3 tidak ditemukan.

| Dataset | Template prediksi | Blind sheet | Model tercatat | Sampel | Baris aspek |
|---|---|---|---|---:|---:|
| D1 | `d1_absa_eval_v2_template.csv` | `d1_absa_eval_v2_blind_annotation_sheet.csv` | `logistic_regression_xlmr` | 46 | 230 |
| D2 | `d2_absa_eval_v2_template.csv` | `d2_absa_eval_v2_blind_annotation_sheet.csv` | `logistic_regression` | 44 | 220 |
| D3 | `d3_absa_eval_v2_template.csv` | `d3_absa_eval_v2_blind_annotation_sheet.csv` | `logistic_regression` | 53 | 265 |

Setiap sampel memiliki tepat lima unit: `produk`, `harga`, `pengiriman`,
`seller`, dan `kemasan`. ID sampel, ID ulasan, nomor baris sumber, teks, dan
pasangan aspek pada template cocok dengan blind sheet. Model, status
prediksi, sentimen prediksi, serta provenance juga terisi pada template.
`prediction_source` adalah `sentimind_model_prediction_not_gold`.

| Dataset | Status seluruh baris | Baris gold/pengenal anotator terisi | Sampel gold lengkap valid | Sampel dikecualikan |
|---|---|---:|---:|---:|
| D1 | 230 `pending` | 0 | 0 dari 46 | 46 |
| D2 | 220 `pending` | 0 | 0 dari 44 | 44 |
| D3 | 265 `pending` | 0 | 0 dari 53 | 53 |

Semua aspek untuk seluruh sampel berstatus menunggu anotasi: Produk, Harga,
Pengiriman, Seller, dan Kemasan. Jumlah keputusan aspek yang belum selesai
masing-masing adalah 230, 220, dan 265. Label gold tidak tersedia; distribusi
gold dan support kelas tidak dapat dihitung.

Status per dataset/aspek:

| Dataset | Produk | Harga | Pengiriman | Seller | Kemasan |
|---|---:|---:|---:|---:|---:|
| D1 | 0/46 valid; 46 pending | 0/46 valid; 46 pending | 0/46 valid; 46 pending | 0/46 valid; 46 pending | 0/46 valid; 46 pending |
| D2 | 0/44 valid; 44 pending | 0/44 valid; 44 pending | 0/44 valid; 44 pending | 0/44 valid; 44 pending | 0/44 valid; 44 pending |
| D3 | 0/53 valid; 53 pending | 0/53 valid; 53 pending | 0/53 valid; 53 pending | 0/53 valid; 53 pending | 0/53 valid; 53 pending |

Legacy `d*_manual_absa_candidates.csv`, template v1, dan file testing bukan
hasil adjudikasi yang memenuhi skema terbaru; semuanya tidak digunakan sebagai
input evaluasi.

## Validasi konfigurasi prediksi

Konfigurasi workflow pada `scripts/annotation_config.py` menetapkan D1 ke
`logistic_regression_xlmr`, D2 ke `logistic_regression`, dan D3 ke
`logistic_regression`. Nilai ini cocok dengan `prediction_model_id` pada
setiap baris template v2 dan metadata generator untuk masing-masing dataset.
Sumber model diberi tanda eksplisit sebagai prediksi, bukan gold. Evaluator dan
mekanisme merge sekarang menolak template dengan model ID yang tidak cocok
dengan konfigurasi tersebut. Model klasifikasi umum yang diterapkan pada teks
ulasan/konteks aspek tetap bukan model ABSA tervalidasi.

## Status metrik

| Dataset | Ekstraksi aspek | Sentimen aspek | End-to-end | Alasan |
|---|---|---|---|---|
| D1 | `not_evaluated` | `not_evaluated` | `not_evaluated` | Tidak ada sampel dengan lima keputusan gold manusia lengkap |
| D2 | `not_evaluated` | `not_evaluated` | `not_evaluated` | Tidak ada sampel dengan lima keputusan gold manusia lengkap |
| D3 | `not_evaluated` | `not_evaluated` | `not_evaluated` | Tidak ada sampel dengan lima keputusan gold manusia lengkap |

Karena support gold valid adalah nol, tidak ada metrik, matriks konfusi, atau
statistik kelas yang sah untuk disajikan per dataset maupun per aspek.
Evaluator yang dijalankan pada template D2 kosong menolak eksekusi dengan
pesan bahwa belum ada anotasi manual lengkap dan tidak membuat laporan skor.
Mekanisme merge juga menolak blind sheet yang masih `pending`; tidak ada file
gabungan yang dibuat.

## Keterbatasan interpretasi saat anotasi tersedia

Sampling yang tercatat memakai ranking SHA-256 deterministik, distratifikasi
berdasarkan aspek hasil prediksi aturan, dengan tambahan stratum tanpa aspek
terprediksi dan batas sepuluh sampel per aspek prediksi. Jumlah review unik
yang terpilih adalah 46/44/53 karena strata dan aspek yang berko-occur dapat
memilih review yang sama. Ini bukan sampel probabilitas yang representatif;
hasilnya tidak boleh digunakan sebagai estimasi prevalensi aspek atau
performa populasi. Label gold yang belum ada juga berarti distribusi kelas,
ketidakseimbangan, dan ukuran support per kelas belum dapat dinilai.

Setelah anotasi independen selesai, lakukan adjudikasi, isi `complete` untuk
semua lima aspek dalam setiap sampel, lalu gunakan `merge_absa_annotations.py`
untuk membuat file baru. Evaluator memeriksa identitas sumber, konteks kutipan,
kelas label, status, provenance model, dan melaporkan unit tak pasti/incomplete
secara terpisah. Evaluasi sentimen aspek hanya bersyarat pada aspek yang gold
dan prediksi sama-sama hadir; end-to-end mensyaratkan aspek dan sentimen cocok.
Metrik itu terpisah dari metrik klasifikasi sentimen keseluruhan pada notebook.
