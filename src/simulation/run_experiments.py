"""Run the 672 simulator runs of the paper.

  python src/simulation/run_experiments.py --eisim EISim --dry-run
  python src/simulation/run_experiments.py --eisim EISim --only P_load-aware_rep07
  python src/simulation/run_experiments.py --eisim EISim --workers 8

Results go to runs/<stage>/<tag>/. The script is resumable: start it again with the
same command. Allow about 3 GB of memory per worker. collect.py then writes
data/outcome_counts.csv.

Stages: P primary, U equal deadlines, K cloud capacity, R correlation, L constant task
lengths, T old load readings, S few helping devices, B budget of yielding, F faster
edge, D fewer devices.
"""
import argparse, collections, csv, glob, os, queue, re, shutil, socket, subprocess, sys, threading, time
H = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EISIM = None                          # set by --eisim
RUNS, WORK = os.path.join(H, "runs"), os.path.join(H, "runs", "_work")
ALL = ["pinned", "pinned-edge", "escalate", "recourse", "yield", "reserve", "high-first", "load-aware",
       "no-devices", "edge", "idle-speed", "random-device", "random-edge", "own-device"]
LOCK, N = threading.Lock(), collections.Counter()


def job(stage, rule, tiers, seed, note="", **o):
    d = dict(devices=4000, mips=5000, cores=2, uniform=False, budget=0.85, refresh=0, share=1, length="exponential")
    assert set(o) <= set(d)
    d.update(o)
    return dict(d, stage=stage, rule=rule, tiers=tiers, seed=seed, tag="_".join(x for x in (stage, rule, os.path.basename(tiers)[:-4].replace("device_tiers_", ""), note) if x))


def jobs():
    w = lambda k: os.path.join(H, "data", "windows", "device_tiers_rep%02d.csv" % k)
    c = lambda n, r, d: os.path.join(H, "data", "correlation", "%s_rho%03d_d%d.csv" % (n, r, d))
    j, W = [], range(12)
    add = lambda stage, rules, note="", **o: j.extend(job(stage, r, w(k), 10 + 10 * k, note, **o) for r in rules for k in W)
    add("P", ALL)
    add("U", ["pinned", "yield", "reserve", "high-first", "load-aware", "edge", "random-device", "recourse"], uniform=True)
    for n in (1, 4, 6, 8, 10, 200):
        add("K", ["pinned"], "c%d" % n, cores=n)
    for n in (1, 10, 200):
        add("K", ["load-aware"], "c%d" % n, cores=n)
    for n in (1, 10):
        add("K", ["no-devices"], "c%d" % n, cores=n)
    j.extend(job("R", r, c(n, x, d), 10 + 10 * d) for n in ("near", "below", "above") for r in ("pinned", "load-aware") for x in (0, 35, 70, 85) for d in range(3))
    add("L", ["pinned", "load-aware", "random-device"], length="constant")
    for s in (10, 60):
        add("T", ["load-aware", "no-devices"], "t%d" % s, refresh=s)
    for s in (0.1, 0.01):
        add("S", ["load-aware"], "s%g" % s, share=s)
    for b in (0.7, 1.0):
        add("B", ["yield"], "b%g" % b, budget=b)
    add("F", ["pinned", "load-aware"], mips=20000)
    for d in (1000, 2000):
        add("D", ["pinned", "load-aware"], "d%d" % d, devices=d)
    assert len({x["tag"] for x in j}) == len(j)
    return j


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s); f.flush(); os.fsync(f.fileno())


def prepare(j, w):
    os.makedirs(w, exist_ok=True)
    S = os.path.join(H, "simulator", "settings")
    shutil.copy(os.path.join(S, "edge_devices.xml"), w)
    s = read(os.path.join(S, "applications.xml"))
    write(os.path.join(w, "applications.xml"), re.sub(r"<latency>[\d.]+</latency>", "<latency>1.0</latency>", s) if j["uniform"] else s)
    s, n = read(os.path.join(S, "edge_datacenters.xml")), 0
    for b in re.findall(r"<datacenter\b.*?</datacenter>", s, re.S):
        if float(re.search(r"<mips>([\d.]+)", b).group(1)) > 1:
            s = s.replace(b, re.sub(r"<mips>[\d.]+</mips>", "<mips>%d</mips>" % j["mips"], b), 1); n += 1
    assert n == 20
    write(os.path.join(w, "edge_datacenters.xml"), s)
    write(os.path.join(w, "cloud.xml"), re.sub(r"<cores>\d+</cores>", "<cores>%d</cores>" % j["cores"], read(os.path.join(S, "cloud.xml")), count=1))
    s = read(os.path.join(S, "simulation_parameters.properties"))
    for k in ("min", "max"):
        s = re.sub(r"(?m)^%s_number_of_edge_devices\s*=.*$" % k, "%s_number_of_edge_devices=%d" % (k, j["devices"]), s)
    write(os.path.join(w, "simulation_parameters.properties"), re.sub(r"(?m)^save_charts\s*=.*$", "save_charts=false", s))


def result(j):
    """Rows of a finished run, or None."""
    f = glob.glob(os.path.join(RUNS, j["stage"], j["tag"], "*", "outcomes.csv"))
    if len(f) != 1:
        return None
    try:
        rows = list(csv.DictReader(open(f[0], encoding="utf-8")))
        n = sum(int(r["returned"]) for r in rows)
        ok = {int(r["devices"]) for r in rows} == {j["devices"]} and 0.5 * 60 * j["devices"] < n <= 60 * j["devices"]
        return rows if ok else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def finished(j):
    try:
        return read(os.path.join(RUNS, j["stage"], j["tag"], ".complete")) == j["tag"] and result(j) is not None
    except OSError:
        return False


def run(j, wid, a, cp):
    out = os.path.join(RUNS, j["stage"], j["tag"])
    if finished(j):
        N["skipped"] += 1
        return True
    w, m = os.path.join(WORK, "s%d" % wid), os.path.join(WORK, "m%d" % wid)
    prepare(j, w)
    if not os.path.isdir(m):
        shutil.copytree(os.path.join(H, "simulator", "pricing_agents"), m)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    log = os.path.join(RUNS, j["stage"], "_logs"); os.makedirs(log, exist_ok=True); log = os.path.join(log, j["tag"] + ".log")
    hf = j["rule"] == "high-first"
    cmd = ["java", "-Xmx" + a.heap] + a.java.split() + ["-Drule=" + ("load-aware" if hf else j["rule"]), "-Dqueue=" + ("high-first" if hf else "fifo"),
           "-Ddevice.tiers.path=" + j["tiers"], "-Dbudget=%s" % j["budget"], "-Drefresh=%s" % j["refresh"], "-Dshare=%s" % j["share"],
           "-Dlength=" + j["length"], "-cp", cp, "com.github.hennas.eisim.Main", "-i", w + "/", "-o", out, "-m", m, "--seed", str(j["seed"])]
    t = time.time()
    with open(log, "w", encoding="utf-8", errors="ignore") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=EISIM).returncode
    if rc or result(j) is None or "Exception" in read_loose(log):
        print_("[FAIL] %s -> %s" % (j["tag"], log)); return False
    for d in glob.glob(os.path.join(out, "*", "Pricelogs*")):
        shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(out, ".complete"), j["tag"])
    N["ok"] += 1
    print_("[ok] %-46s %4.1f min   done %d of %d" % (j["tag"], (time.time() - t) / 60, N["ok"] + N["skipped"], a.total))
    return True


def read_loose(p):
    with open(p, encoding="utf-8", errors="ignore") as f:
        return f.read()


def print_(s):
    with LOCK:
        print(s, flush=True)


def stop_leftovers():
    if os.name == "nt":
        # java processes left by an interrupted start of this script
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains('%s') } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % WORK)
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True); time.sleep(2)
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)


def main():
    global EISIM, RUNS, WORK
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--eisim", help="EISim folder prepared with install.py")
    p.add_argument("--runs", default=RUNS)
    p.add_argument("--workers", type=int, default=8); p.add_argument("--heap", default="3g"); p.add_argument("--java", default="-XX:+UseSerialGC")
    p.add_argument("--only", nargs="*"); p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    RUNS = os.path.abspath(a.runs)
    WORK = os.path.join(RUNS, "_work")
    J = [j for j in jobs() if not a.only or j["tag"] in a.only]
    miss = sorted({j["tiers"] for j in J if not os.path.exists(j["tiers"])})
    if miss:
        raise SystemExit("missing: " + ", ".join(miss))
    print("%d runs, %d still to do   %s" % (len(J), sum(not finished(j) for j in J), dict(collections.Counter(j["stage"] for j in J))))
    if a.dry_run:
        print("\n".join(j["tag"] for j in J))
        return 0
    if not a.eisim:
        raise SystemExit("--eisim is required")
    EISIM = os.path.join(os.path.abspath(a.eisim), "EISim")
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 47614))
    except OSError:
        raise SystemExit("Already running in another window. Nothing was started.")
    stop_leftovers()
    shutil.rmtree(WORK, ignore_errors=True)
    cp = os.path.join(EISIM, "target", "classes") + os.pathsep + read(os.path.join(EISIM, "target", "classpath.txt")).strip()
    a.total, q = len(J), queue.Queue()
    for j in J:
        q.put(j)

    def work(wid):
        while True:
            try:
                j = q.get_nowait()
            except queue.Empty:
                return
            for k in (1, 2):
                try:
                    if run(j, wid, a, cp):
                        break
                except Exception as e:
                    print_("[FAIL] %s %r" % (j["tag"], e))
                time.sleep(3)
            else:
                N["failed"] += 1
    ts = [threading.Thread(target=work, args=(i,), daemon=True) for i in range(a.workers)]
    t = time.time()
    [x.start() for x in ts]
    while any(x.is_alive() for x in ts):
        time.sleep(1)
    print("finished in %.1f h: ok %d, failed %d, skipped %d" % ((time.time() - t) / 3600, N["ok"], N["failed"], N["skipped"]))
    return 1 if N["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
