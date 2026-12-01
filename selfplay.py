"""Self-play tournament harness AGEN-3, Perintah #004 Fase B.

Mengadu varian bobot eval head-to-head: DEFAULT vs VARIANT_3 (king 340)
vs MOB3 (mobility 3) vs ADV6 (rank_step 6). Round-robin 6 pairing x
40 game = 240 game, bukaan acak 3-ply terseed, warna bergantian,
aturan seri spec (40 ply tanpa capture / 400 ply).

Move generator di file ini (gen_moves/apply_move, bitboard, memakai
tabel _STEP/_JUMP eval.py) WAJIB lolos gerbang verifikasi dulu:
crosscheck melawan generator referensi INDEPENDEN berbasis koordinat
di test_eval.py (ref_gen_moves) pada >= 300 posisi acak terseed --
set langkah harus sama persis -- plus counts vs _count_moves eval.py.
Turnamen tidak jalan bila gerbang gagal.

Catatan protokol: arena Mica (AGEN-4) belum dipublikasikan ke repo
bersama saat harness ini dijalankan, jadi dipakai harness lokal yang
mengikuti protokol yang sama (bukaan 3-ply terseed, tukar warna,
W/D/L + estimasi Elo, validasi langkah ilegal vs generator referensi).

Jalankan:  python3 selfplay.py            (gerbang + kalibrasi + turnamen)
           python3 selfplay.py --gate     (gerbang verifikasi saja)
"""
import itertools
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval as E          # noqa: E402  (modul yang diadu)
import test_eval as T     # noqa: E402  (generator referensi independen)

_STEP, _JUMP = E._STEP, E._JUMP

VARIANTS = {
    "DEFAULT": E.DEFAULT,
    "VARIANT_3": E.VARIANT_3,
    "MOB3": dict(E.DEFAULT, mobility=3),
    "ADV6": dict(E.DEFAULT, rank_step=6),
}

MATE = 1_000_000
INF = 10 ** 9


# ------------------------------------------------------------- move gen
def _cap_paths(men, kings, emen, eking, sq, is_king, side):
    """Semua rangkaian capture lengkap dari bidak di sq.

    Mengembalikan list path; tiap path = list kotak yang dikunjungi,
    mulai dari sq. Kosong bila bidak di sq tidak punya lompatan.
    Struktur meniru _captures_from eval.py tapi merekam path.
    """
    dirs = (0, 1, 2, 3) if is_king else ((0, 1) if side == 0 else (2, 3))
    enemy = emen | eking
    occupied = men | kings | enemy
    far = 7 if side == 0 else 0
    out = []
    for d in dirs:
        mid, land = _JUMP[sq][d]
        if mid < 0 or land < 0:
            continue
        if not (enemy >> mid) & 1 or (occupied >> land) & 1:
            continue
        if is_king:
            kings2 = (kings & ~(1 << sq)) | (1 << land)
            men2 = men
        else:
            men2 = (men & ~(1 << sq)) | (1 << land)
            kings2 = kings
        if (emen >> mid) & 1:
            emen2, eking2 = emen & ~(1 << mid), eking
        else:
            emen2, eking2 = emen, eking & ~(1 << mid)
        if not is_king and land // 4 == far:
            out.append([sq, land])  # crowning: langkah berakhir
        else:
            rest = _cap_paths(men2, kings2, emen2, eking2,
                              land, is_king, side)
            if rest:
                out.extend([sq] + p for p in rest)
            else:
                out.append([sq, land])
    return out


def gen_moves(bb, side):
    """Semua langkah legal: list path (list kotak yang dikunjungi)."""
    p0, p1, k0, k1 = bb
    if side == 0:
        men, kings, emen, eking = p0, k0, p1, k1
        mdirs = (0, 1)
    else:
        men, kings, emen, eking = p1, k1, p0, k0
        mdirs = (2, 3)
    caps = []
    for pieces, is_king in ((men, False), (kings, True)):
        b = pieces
        while b:
            lsb = b & -b
            sq = lsb.bit_length() - 1
            b ^= lsb
            caps.extend(_cap_paths(men, kings, emen, eking,
                                   sq, is_king, side))
    if caps:
        return caps  # capture wajib: hanya capture yang legal
    occupied = p0 | p1 | k0 | k1
    moves = []
    for pieces, is_king in ((men, False), (kings, True)):
        dirs = (0, 1, 2, 3) if is_king else mdirs
        b = pieces
        while b:
            lsb = b & -b
            sq = lsb.bit_length() - 1
            b ^= lsb
            for d in dirs:
                t = _STEP[sq][d]
                if t >= 0 and not (occupied >> t) & 1:
                    moves.append([sq, t])
    return moves


def _fr(sq):
    """Kotak -> (file, rank) 0-based."""
    r, x = divmod(sq, 4)
    return 2 * x + (r % 2), r


def apply_move(bb, side, path):
    """Terapkan path; kembalikan (bitboard baru, apakah capture)."""
    B = [bb[0], bb[1], bb[2], bb[3]]
    if side == 0:
        mi, ki, ei, eki = 0, 2, 1, 3
    else:
        mi, ki, ei, eki = 1, 3, 0, 2
    start, end = path[0], path[-1]
    is_king = (B[ki] >> start) & 1 == 1
    captured = False
    fa, ra = _fr(start)
    for nxt in path[1:]:
        fb, rb = _fr(nxt)
        if abs(fb - fa) == 2:  # lompatan: buang bidak di kotak tengah
            mid = E._sq_of((fa + fb) // 2, (ra + rb) // 2)
            if (B[ei] >> mid) & 1:
                B[ei] &= ~(1 << mid)
            else:
                B[eki] &= ~(1 << mid)
            captured = True
        fa, ra = fb, rb
    if is_king:
        B[ki] &= ~(1 << start)
        B[ki] |= 1 << end
    else:
        B[mi] &= ~(1 << start)
        far = 7 if side == 0 else 0
        if end // 4 == far:
            B[ki] |= 1 << end  # crowning
        else:
            B[mi] |= 1 << end
    return (B[0], B[1], B[2], B[3]), captured


def move_str(path):
    return "".join(T.sq_name(s) for s in path)


# ------------------------------------------------------- gerbang verif.
def gate(n_positions=500, seed=20261201):
    """Crosscheck gen_moves vs ref_gen_moves + _count_moves.

    Posisi acak dibuat dengan resep yang sama seperti T13 test_eval.py
    (sample kotak + jenis acak), diperbanyak ke 500 posisi x 2 sisi.
    """
    rng = random.Random(seed)
    bad = 0
    checked = 0
    for t in range(n_positions):
        squares = rng.sample(range(32), rng.randint(0, 16))
        p0 = p1 = k0 = k1 = 0
        for s in squares:
            kind = rng.choice(("p0", "p1", "k0", "k1"))
            if kind == "p0":
                p0 |= 1 << s
            elif kind == "p1":
                p1 |= 1 << s
            elif kind == "k0":
                k0 |= 1 << s
            else:
                k1 |= 1 << s
        bb = (p0, p1, k0, k1)
        pos = T.pos_of(bb)
        for side in (0, 1):
            mine = {move_str(m) for m in gen_moves(bb, side)}
            ref = set(T.ref_gen_moves(pos, side))
            cnt = E._count_moves(bb, side)
            checked += 1
            if mine != ref or len(mine) != cnt:
                bad += 1
                if bad <= 5:
                    print(f"  MISMATCH t={t} side={side} pos={pos}\n"
                          f"    gen={sorted(mine)}\n"
                          f"    ref={sorted(ref)}\n"
                          f"    count_moves={cnt}")
    print(f"GATE: {checked} cek (posisi x sisi), {bad} mismatch")
    return bad == 0


# ---------------------------------------------------------------- search
def _cap_value(bb, side, path):
    """Nilai material bidak yang dilompati path (untuk move ordering)."""
    if side == 0:
        emen, eking = bb[1], bb[3]
    else:
        emen, eking = bb[0], bb[2]
    val = 0
    fa, ra = _fr(path[0])
    for nxt in path[1:]:
        fb, rb = _fr(nxt)
        if abs(fb - fa) == 2:
            mid = E._sq_of((fa + fb) // 2, (ra + rb) // 2)
            val += 300 if (eking >> mid) & 1 else 100
        fa, ra = fb, rb
    return val


def _order(bb, side, moves):
    """Urutan deterministik: capture bernilai besar dulu, lalu path."""
    moves.sort(key=lambda mv: (-_cap_value(bb, side, mv), tuple(mv)))
    return moves


def _search(bb, side, depth, w_move, w_other, alpha, beta, ply):
    """Negamax alpha-beta; skor dari sudut pandang side yang jalan.

    w_move = bobot pemain yang jalan di node ini, w_other = lawannya;
    tiap pemain menilai daun dengan bobotnya sendiri.
    """
    moves = gen_moves(bb, side)
    if not moves:
        return -MATE + ply  # tidak ada langkah legal = kalah
    if depth == 0:
        return E.eval_with(bb, side, w_move)
    best = -INF
    for mv in _order(bb, side, moves):
        nbb, _ = apply_move(bb, side, mv)
        sc = -_search(nbb, 1 - side, depth - 1, w_other, w_move,
                      -beta, -alpha, ply + 1)
        if sc > best:
            best = sc
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best


def choose_move(bb, side, depth, w_move, w_other):
    moves = _order(bb, side, gen_moves(bb, side))
    best_mv, best_sc, alpha = None, -INF, -INF
    for mv in moves:
        nbb, _ = apply_move(bb, side, mv)
        sc = -_search(nbb, 1 - side, depth - 1, w_other, w_move,
                      -INF, -alpha, 1)
        if sc > best_sc:
            best_sc, best_mv = sc, mv
        if sc > alpha:
            alpha = sc
    return best_mv


# ------------------------------------------------------------------ game
def play_game(name0, name1, seed, depth, validate_ref=False):
    """Satu game: name0 main side 0 (Black), name1 side 1 (White).

    Bukaan: 3 ply langkah legal acak dari posisi awal (rng terseed).
    Kembalikan dict hasil. validate_ref=True memeriksa set langkah
    gen_moves == ref_gen_moves pada posisi setelah bukaan.
    """
    w = {0: VARIANTS[name0], 1: VARIANTS[name1]}
    names = {0: name0, 1: name1}
    rng = random.Random(seed)
    bb, side, plies, nocap = E._START, 0, 0, 0
    t0 = time.time()
    for _ in range(3):  # bukaan 3 ply
        mv = rng.choice(gen_moves(bb, side))
        bb, cap = apply_move(bb, side, mv)
        nocap = 0 if cap else nocap + 1
        plies += 1
        side = 1 - side
    if validate_ref:
        mine = {move_str(m) for m in gen_moves(bb, side)}
        ref = set(T.ref_gen_moves(T.pos_of(bb), side))
        if mine != ref:
            raise AssertionError(
                f"validasi ref gagal seed={seed}: gen={sorted(mine)} "
                f"ref={sorted(ref)}")
    winner = "DRAW"
    while True:
        if nocap >= 40 or plies >= 400:  # aturan seri spec
            winner = "DRAW"
            break
        if not gen_moves(bb, side):
            winner = names[1 - side]  # side yang jalan tidak bisa gerak
            break
        mv = choose_move(bb, side, depth, w[side], w[1 - side])
        bb, cap = apply_move(bb, side, mv)
        nocap = 0 if cap else nocap + 1
        plies += 1
        side = 1 - side
    return {"variant_side0": name0, "variant_side1": name1, "seed": seed,
            "winner": winner, "plies": plies,
            "seconds": round(time.time() - t0, 3)}


# -------------------------------------------------------------- kalibrasi
def calibrate():
    """Timing 4 game sampel depth 6; proyeksikan total 240 game.

    Bila proyeksi > ~90 menit, turun ke depth 5 (keputusan dicatat).
    """
    print("KALIBRASI: 4 game sampel DEFAULT vs VARIANT_3 @ depth 6 ...")
    t0 = time.time()
    for i in range(4):
        a, b = ("DEFAULT", "VARIANT_3") if i % 2 == 0 \
            else ("VARIANT_3", "DEFAULT")
        r = play_game(a, b, seed=900001 + i, depth=6)
        print(f"  sampel {i + 1}: {a} vs {b} -> {r['winner']} "
              f"({r['plies']} ply, {r['seconds']:.1f} dtk)")
    total = time.time() - t0
    projected = total / 4 * 240
    print(f"KALIBRASI: total sampel {total:.1f} dtk, "
          f"proyeksi 240 game @ depth 6 = {projected / 60:.1f} menit")
    if projected > 90 * 60:
        print("KEPUTUSAN: proyeksi > 90 menit -> depth 5 dipakai.")
        return 5, projected
    print("KEPUTUSAN: proyeksi <= 90 menit -> depth 6 dipakai.")
    return 6, projected


# -------------------------------------------------------------- turnamen
def bradley_terry(names, scores, games_between, iters=1000):
    """Fit Bradley-Terry (skor: menang 1, seri 0.5) via iterasi MM.

    Kembalikan rating ala Elo terpusat ke mean 0.
    """
    s = {n: 1.0 for n in names}
    for _ in range(iters):
        new = {}
        for n in names:
            denom = 0.0
            for m in names:
                if m != n and games_between[(n, m)]:
                    denom += games_between[(n, m)] / (s[n] + s[m])
            new[n] = scores[n] / denom if denom > 0 else s[n]
        # normalisasi: geometric mean = 1 (cegah drift skala)
        g = math.exp(sum(math.log(max(v, 1e-12)) for v in new.values())
                     / len(new))
        s = {n: v / g for n, v in new.items()}
    return {n: 400 * math.log10(max(s[n], 1e-12)) for n in names}


def main():
    if not gate():
        print("GERBANG GAGAL -- turnamen DIBATALKAN.")
        return 1
    if "--gate" in sys.argv:
        print("Gerbang lolos; mode --gate, turnamen tidak dijalankan.")
        return 0
    depth, projected6 = calibrate()

    here = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(here, "work", "faseb-games.csv")
    os.makedirs(os.path.join(here, "work"), exist_ok=True)
    names = list(VARIANTS)
    pairings = list(itertools.combinations(names, 2))
    games_per_pairing = 40

    rows = []
    t_start = time.time()
    with open(csv_path, "w") as f:
        f.write("game_id,pairing,variant_side0,variant_side1,seed,"
                "winner,plies,seconds\n")
        gid = 0
        for pi, (a, b) in enumerate(pairings):
            for g in range(games_per_pairing):
                # warna bergantian: genap a=side0, ganjil b=side0
                s0, s1 = (a, b) if g % 2 == 0 else (b, a)
                seed = 20261201 + pi * 1000 + g
                r = play_game(s0, s1, seed=seed, depth=depth,
                              validate_ref=True)
                gid += 1
                f.write(f"{gid},{a} vs {b},{s0},{s1},{seed},"
                        f"{r['winner']},{r['plies']},{r['seconds']}\n")
                f.flush()
                rows.append((a, b, r))
                if gid % 10 == 0:
                    el = time.time() - t_start
                    eta = el / gid * (240 - gid)
                    print(f"  [{gid}/240] {el / 60:.1f} menit jalan, "
                          f"ETA {eta / 60:.1f} menit", flush=True)
    total_time = time.time() - t_start

    # ---- agregasi
    pair_stats = {}   # (a,b) -> [W_a, D, L_a]
    tot = {n: [0, 0, 0] for n in names}          # W, D, L
    pts = {n: 0.0 for n in names}
    games_between = {(x, y): 0 for x in names for y in names if x != y}
    for a, b, r in rows:
        ps = pair_stats.setdefault((a, b), [0, 0, 0])
        for x, y in ((a, b), (b, a)):
            games_between[(x, y)] += 1
        if r["winner"] == "DRAW":
            ps[1] += 1
            tot[a][1] += 1
            tot[b][1] += 1
            pts[a] += 0.5
            pts[b] += 0.5
        else:
            win, lose = r["winner"], (b if r["winner"] == a else a)
            tot[win][0] += 1
            tot[lose][2] += 1
            pts[win] += 1.0
            if win == a:
                ps[0] += 1
            else:
                ps[2] += 1
    bt = bradley_terry(names, pts, games_between)
    ngames = {n: sum(tot[n]) for n in names}
    scorepct = {n: 100.0 * pts[n] / ngames[n] for n in names}
    winner = max(names, key=lambda n: (bt[n], scorepct[n]))
    avg_plies = sum(r["plies"] for _, _, r in rows) / len(rows)
    draws = sum(1 for _, _, r in rows if r["winner"] == "DRAW")

    lines = []
    lines.append("# Fase B — Self-play Tournament AGEN-3 (Perintah #004)")
    lines.append("")
    lines.append(f"- Tanggal jalan: {time.strftime('%Y-%m-%d %H:%M %Z')}")
    lines.append(f"- Depth search: {depth} (kalibrasi: proyeksi depth 6 "
                 f"= {projected6 / 60:.1f} menit untuk 240 game; "
                 f"aturan: > 90 menit -> depth 5)")
    lines.append("- Gerbang verifikasi generator: PASS "
                 "(500 posisi acak x 2 sisi, 0 mismatch vs ref_gen_moves "
                 "dan _count_moves)")
    lines.append("- Desain: round-robin 4 varian, 6 pairing x 40 game "
                 "= 240 game; bukaan acak 3-ply terseed; warna "
                 "bergantian (20 game per warna per pairing); seri = "
                 "40 ply tanpa capture atau 400 ply; validasi langkah "
                 "vs generator referensi di setiap game (posisi bukaan).")
    lines.append(f"- Total waktu turnamen: {total_time / 60:.1f} menit; "
                 f"rata-rata {avg_plies:.1f} ply/game; "
                 f"seri {draws}/240 ({100.0 * draws / 240:.1f}%).")
    lines.append("")
    lines.append("## Hasil per pairing (dari sudut varian pertama)")
    lines.append("")
    lines.append("| Pairing | W | D | L |")
    lines.append("|---|---|---|---|")
    for (a, b), (w, d, l) in pair_stats.items():
        lines.append(f"| {a} vs {b} | {w} | {d} | {l} |")
    lines.append("")
    lines.append("## Total per varian")
    lines.append("")
    lines.append("| Varian | W | D | L | Skor % | Elo BT (relatif) |")
    lines.append("|---|---|---|---|---|---|")
    for n in sorted(names, key=lambda n: -bt[n]):
        w, d, l = tot[n]
        lines.append(f"| {n} | {w} | {d} | {l} | {scorepct[n]:.1f} | "
                     f"{bt[n]:+.0f} |")
    lines.append("")
    lines.append("Metode Elo: fit Bradley-Terry (iterasi MM, menang=1, "
                 "seri=0.5) atas seluruh 240 game; rating terpusat ke "
                 "mean 0, satuan ala Elo (400 * log10 rasio kekuatan).")
    lines.append("")
    lines.append(f"## Konfigurasi pemenang: {winner}")
    lines.append("")
    lines.append(f"```python\n{winner} = {VARIANTS[winner]}\n```")
    lines.append("")
    lines.append("Log lengkap per game: work/faseb-games.csv "
                 "(pairing, warna, seed, pemenang, ply, durasi).")
    lines.append("")
    lines.append("Catatan: arena Mica (AGEN-4) belum dipublikasikan ke "
                 "repo bersama saat turnamen ini dijalankan; dipakai "
                 "harness lokal selfplay.py yang mengikuti protokol "
                 "yang sama (bukaan 3-ply terseed, tukar warna, W/D/L "
                 "+ estimasi Elo, validasi langkah ilegal vs generator "
                 "referensi independen).")
    summary = "\n".join(lines) + "\n"
    with open(os.path.join(here, "work", "faseb-summary.md"), "w") as f:
        f.write(summary)
    print(summary)
    print(f"SELESAI. CSV: {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
