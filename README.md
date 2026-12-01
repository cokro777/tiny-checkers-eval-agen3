# Modul Evaluasi — AGEN-3, Perintah #004 (tiny-checkers-01)

Fase A: modul evaluasi untuk varian 3 (cokro777) — depth 8, node budget
75.000, king lebih kuat dari baseline. Bukan main.py final, bukan
submit. Integrasi + submit adalah Fase B (AGEN-5).

## File

| File | Isi |
|---|---|
| `eval.py` | Modul eval: `eval(bitboards, side)` + `eval_quiescence` + `eval_with` |
| `test_eval.py` | 70 assertion, termasuk move generator referensi independen + 300 posisi acak |
| `benchmark.py` | Benchmark kecepatan eval + implikasi node budget |
| `WEIGHTS.md` | Penjelasan tiap bobot dan alasan king 340 |
| `run-log.md` | Log langkah, keputusan, hasil tes/benchmark, session build |
| `LICENSE` | MIT |
| `lab/` | Kit kontes yang diunduh (bukan bagian entri) |
| `work/` | Output mentah tes + benchmark |

## Cara pakai

```python
import eval as E

# posisi awal: (p0, p1, k0, k1); bit i = kotak i (0-31: a1..h8)
bb = E._START
E.eval(bb, 0)                        # 0  (posisi awal, sudut pandang Black)
E.eval(bb, 1)                        # 0
E.eval_with(bb, 0, E.VARIANT_3)      # bobot varian 3 (king 340)
E.eval_quiescence(bb, 0)             # tanpa mobilitas, untuk daun quiescence
E._components(bb, E.DEFAULT, True)   # dict komponen (debug/tes)
```

Bitboard: `p0` = man side 0 (Black, home rank 1), `p1` = man side 1
(White, home rank 8), `k0`/`k1` = king. Side 0 bergerak menuju rank 8,
side 1 menuju rank 1. `eval` mengembalikan int dari sudut pandang
side yang jalan; `eval(pos, 0) == -eval(pos, 1)` selalu berlaku.

## Interface (spec §6 — jangan diubah)

- `eval(bitboards, side)` — bobot DEFAULT (spec §3 persis).
- `eval_quiescence(bitboards, side)` — sama, tanpa mobilitas.
- `eval_with(bitboards, side, weights, mobility=True)` — bobot eksplisit.

## Bobot

DEFAULT (spec): man 100, king 300, center 5, back-rank 10,
rank-step 3, mobilitas 1, endgame (kedua sisi ≤ 3 bidak) = material saja.
VARIANT_3: sama, kecuali **king 340** — lihat `WEIGHTS.md` untuk alasan
lengkap (ringkas: house menilai king hanya 130, baseline 300; 340
mengeksploitasi misevaluasi itu tanpa melewati 3,5 man).

## Hasil tes (2026-12-01)

`python3 test_eval.py` → **SEMUA TES PASS** (70 assertion, exit 0).
Yang diuji: tiap komponen (material, center, back-rank, rank, mobilitas,
endgame material-only) dengan nilai yang dihitung tangan; posisi awal = 0;
simetri/antisimetri sudut pandang; capture wajib; multi-jump dengan
pilihan lanjutan (`a3c5e7` vs `a3c5a7`); posisi terblokir (0 langkah);
determinisme; quiescence = eval − mobilitas; tabel langkah vs rumus
koordinat; crosscheck 300 posisi acak (seed 20261201) antara
`_count_moves` dan move generator referensi independen — 0 mismatch.

Selama pengembangan, tes menemukan 3 bug nyata (semua diperbaiki,
lihat `run-log.md`): shift negatif saat lompatan keluar papan,
urutan kotak multi-jump di generator referensi, dan ekspektasi rank
bonus yang terhitung ganda di tes.

## Hasil benchmark (2026-12-01, CPython 3.12.3, x86_64, VM ini)

| Posisi | calls/detik | us/call |
|---|---|---|
| start (24 bidak) | 46.914 | 21,32 |
| midgame (16 bidak) | 65.585 | 15,25 |
| endgame (4 bidak) | 1.442.947 | 0,69 |
| capture (8 bidak) | 95.387 | 10,48 |
| `eval_quiescence` midgame | 463.288 | 2,16 |
| `_count_moves` start/midgame | 113.745 / 159.720 | 8,79 / 6,26 |

Asumsi pesimis 1 eval per node: 75.000 node = 1,14–1,60 dtk per langkah
(masih di bawah batas 10 dtk/langkah). Realistis (eval hanya di daun
alpha-beta): ~0,1–0,3 dtk per langkah. Peringatan jujur: jam trial
360 dtk / 24 game (~15 dtk per game) adalah batas yang mengikat —
search Fase B HARUS mengukur nodes/detik nyatanya. Detail di
`benchmark.py` dan `work/benchmark-run-1.txt`. Trial memakai 1 CPU +
Python 3.13; angka di sini indikatif.

## Catatan integrasi (untuk AGEN-5)

1. **Ganti `_count_moves` dengan `gen_moves` AGEN-1.** Di `eval.py`,
   satu-satunya titik kontak adalah `_count_moves(bitboards, side)`.
   Ganti isinya dengan `len(gen_moves(bitboards, side))` (atau hitung
   dari daftar move yang sama) — rumus eval tidak berubah. Sampai
   itu terjadi, `_count_moves` adalah penghitung referensi yang sudah
   terverifikasi melawan generator independen di `test_eval.py`.
2. **Pilih bobot final.** `eval()` memakai DEFAULT; entri varian 3
   memakai `VARIANT_3` (king 340). Keputusan final (340 vs 330/350/
   300) lewat self-play di Fase B; bila 340 kalah, fallback ke DEFAULT.
3. **Minify.** `eval.py` saat ini 9.514 byte — JAUH di atas batas
   main.py 4.096 byte. Saat digabung ke main.py final: hapus semua
   komentar/docstring, pendekkan nama, gabung dengan move-gen +
   search AGEN-1/AGEN-2, dan ukur ulang byte + kecepatan. Jangan
   pernah submit file ini apa adanya.
4. **Stdlib saja, tanpa impor.** `eval.py` tidak mengimpor apa pun
   (bahkan `bit_count` adalah method int) — aman untuk batasan main.py.
   `test_eval.py`/`benchmark.py` memakai `random`/`time`/`sys` hanya
   sebagai perkakas lab, bukan bagian engine.
5. **Determinisme.** Eval murni fungsi posisi: tanpa clock, tanpa
   random, tanpa state global yang berubah. Aman untuk replay trial.
6. **Transkrip.** Sesi build Fase A: lihat `run-log.md` (session id
   tercatat di sana; parent menambahkan session id-nya saat bundel).
