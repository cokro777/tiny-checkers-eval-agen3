# Fase B — Self-play Tournament AGEN-3 (Perintah #004)

- Tanggal jalan: 2026-12-01 16:47 UTC
- Depth search: 6 (kalibrasi: proyeksi depth 6 = 59.4 menit untuk 240 game; aturan: > 90 menit -> depth 5)
- Gerbang verifikasi generator: PASS (500 posisi acak x 2 sisi, 0 mismatch vs ref_gen_moves dan _count_moves)
- Desain: round-robin 4 varian, 6 pairing x 40 game = 240 game; bukaan acak 3-ply terseed; warna bergantian (20 game per warna per pairing); seri = 40 ply tanpa capture atau 400 ply; validasi langkah vs generator referensi di setiap game (posisi bukaan).
- Total waktu turnamen: 40.5 menit; rata-rata 96.8 ply/game; seri 188/240 (78.3%).

## Hasil per pairing (dari sudut varian pertama)

| Pairing | W | D | L |
|---|---|---|---|
| DEFAULT vs VARIANT_3 | 6 | 32 | 2 |
| DEFAULT vs MOB3 | 4 | 29 | 7 |
| DEFAULT vs ADV6 | 3 | 32 | 5 |
| VARIANT_3 vs MOB3 | 5 | 28 | 7 |
| VARIANT_3 vs ADV6 | 6 | 30 | 4 |
| MOB3 vs ADV6 | 2 | 37 | 1 |

## Total per varian

| Varian | W | D | L | Skor % | Elo BT (relatif) |
|---|---|---|---|---|---|
| MOB3 | 16 | 94 | 10 | 52.5 | +13 |
| DEFAULT | 13 | 93 | 14 | 49.6 | -2 |
| ADV6 | 10 | 99 | 11 | 49.6 | -2 |
| VARIANT_3 | 13 | 90 | 17 | 48.3 | -9 |

Metode Elo: fit Bradley-Terry (iterasi MM, menang=1, seri=0.5) atas seluruh 240 game; rating terpusat ke mean 0, satuan ala Elo (400 * log10 rasio kekuatan).

## Konfigurasi pemenang: MOB3

```python
MOB3 = {'man': 100, 'king': 300, 'center': 5, 'back_rank': 10, 'rank_step': 3, 'mobility': 3, 'endgame_max': 3}
```

Log lengkap per game: work/faseb-games.csv (pairing, warna, seed, pemenang, ply, durasi).

Catatan: arena Mica (AGEN-4) belum dipublikasikan ke repo bersama saat turnamen ini dijalankan; dipakai harness lokal selfplay.py yang mengikuti protokol yang sama (bukaan 3-ply terseed, tukar warna, W/D/L + estimasi Elo, validasi langkah ilegal vs generator referensi independen).
