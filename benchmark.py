"""Benchmark kecepatan eval (AGEN-3, Perintah #004).

Mengukur eval calls/detik pada 3 jenis posisi, kecepatan _count_moves,
dan implikasinya untuk node budget varian 3 (depth 8, 75.000 node).

Jalankan:  python3 benchmark.py
"""
import platform
import sys
import time

sys.path.insert(0, ".")
import eval as E  # noqa: E402

FILES = "abcdefgh"


def sq(name):
    f = FILES.index(name[0])
    r = int(name[1]) - 1
    return r * 4 + (f - (r % 2)) // 2


def bb(p0=(), p1=(), k0=(), k1=()):
    def m(names):
        v = 0
        for n in names:
            v |= 1 << sq(n)
        return v
    return (m(p0), m(p1), m(k0), m(k1))


START = E._START
MIDGAME = bb(
    p0=["a3", "c3", "e3", "g3", "b4", "d4", "f4"],
    p1=["a7", "c7", "e7", "g7", "b6", "d6", "f6"],
    k0=["e5"], k1=["c5"])
ENDGAME = bb(p0=["a1"], p1=["b2"], k0=["d4"], k1=["h8"])
CAPTURE = bb(p0=["a3", "a1", "b2", "h2"], p1=["b4", "d6", "b6", "h8"])


def timeit(fn, n):
    fn()  # warmup
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    dt = time.perf_counter() - t0
    return n / dt, dt / n * 1e6  # calls/detik, mikrodetik per call


def main():
    print(f"mesin: {platform.python_implementation()} "
          f"{platform.python_version()} on {platform.machine()}, "
          f"nproc lewat os.cpu_count() belum tentu = CPU trial (1 CPU)")
    import os
    print(f"os.cpu_count() = {os.cpu_count()}")
    print(f"eval START     = {E.eval(START, 0)}")
    print(f"eval MIDGAME   = {E.eval(MIDGAME, 0)}")
    print(f"eval ENDGAME   = {E.eval(ENDGAME, 0)} (endgame: material saja)")
    print(f"eval CAPTURE   = {E.eval(CAPTURE, 0)}")
    print()
    n = 20000
    results = {}
    for name, pos in (("start (24 bidak)", START),
                      ("midgame (16 bidak)", MIDGAME),
                      ("endgame (4 bidak)", ENDGAME),
                      ("capture (8 bidak)", CAPTURE)):
        cps, us = timeit(lambda p=pos: E.eval(p, 0), n)
        results[name] = (cps, us)
        print(f"eval {name}: {cps:,.0f} calls/detik ({us:.2f} us/call)")
    print()
    for name, pos in (("start", START), ("midgame", MIDGAME),
                      ("endgame", ENDGAME)):
        cps, us = timeit(lambda p=pos: E._count_moves(p, 0), n)
        print(f"_count_moves {name}: {cps:,.0f} calls/detik ({us:.2f} us/call)")
    print()
    cps, us = timeit(lambda: E.eval_with(MIDGAME, 0, E.VARIANT_3), n)
    print(f"eval VARIANT_3 midgame: {cps:,.0f} calls/detik ({us:.2f} us/call)")
    cps_q, us_q = timeit(lambda: E.eval_quiescence(MIDGAME, 0), n)
    print(f"eval_quiescence midgame: {cps_q:,.0f} calls/detik "
          f"({us_q:.2f} us/call) -- tanpa mobilitas")
    print()
    print("Implikasi node budget varian 3 (75.000 node/langkah):")
    for name, (cps, us) in results.items():
        secs = 75000 / cps
        print(f"  {name}: 75.000 eval = {secs:.2f} detik "
              f"(batas per langkah 10 dtk, jam per game 15 dtk)")
    worst = max(us for _, us in results.values())
    print(f"  kasus terburuk {worst:.2f} us/eval -> "
          f"75.000 node = {75000 * worst / 1e6:.2f} detik per langkah")
    print()
    print("BACAAN JUJUR (bukan hanya angka terbaik):")
    print("  * Angka di atas memakai asumsi PESIMIS 1 eval per node.")
    print("    Pada alpha-beta sungguhan eval hanya dipanggil di daun;")
    print("    daun biasanya sebagian kecil dari total node, jadi biaya")
    print("    eval riil per langkah kira-kira 0,1-0,3 dtk, bukan 1,7 dtk.")
    print("  * Batas yang mengikat adalah jam trial: 360 dtk / 24 game")
    print("    (~15 dtk per game, boleh dipakai fleksibel antar game).")
    print("    Dengan ~50 langkah sendiri per game, anggaran per langkah")
    print("    hanya ~0,3 dtk: search (AGEN-2/AGEN-5) HARUS mengukur")
    print("    nodes/detik nyatanya dan memastikan 75k node muat.")
    print("  * eval_quiescence (tanpa mobilitas) lebih murah dan dipakai")
    print("    di daun quiescence; mobilitas penuh hanya di daun search.")
    print("  * VM ini: 4 CPU berbagi (trial dibatasi 1 CPU, Python 3.13);")
    print("    angka di trial bisa sedikit lebih lambat dari sini.")


if __name__ == "__main__":
    main()
