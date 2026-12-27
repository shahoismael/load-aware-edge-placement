"""Run the 528 simulator configurations of the paper.

  python src/simulation/run_experiments.py --eisim EISim --dry-run
  python src/simulation/run_experiments.py --eisim EISim --workers 6
  python src/simulation/run_experiments.py --eisim EISim --stage B1 C
  python src/simulation/run_experiments.py --eisim EISim --only B4_severity_r025_s0_esc

Each configuration sweeps 1,000 to 4,000 devices. Results go to runs/<stage>/<tag>/.
The script is resumable: start it again with the same command after an interruption.
Allow about 5 GB of memory per worker. collect.py turns the output into
data/outcome_counts.csv.

Stages: B1 primary comparison, B2 cloud capacity, B3 uniform deadline, B4 unbounded
escalation, B5 correlation, C bounded recourse and deadline budget.
"""
import argparse
import csv
import glob
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SETTINGS = os.path.join(ROOT, "simulator", "settings")
AGENTS = os.path.join(ROOT, "simulator", "pricing_agents")
WINDOWS = os.path.join(ROOT, "data", "windows")
TRACES = os.path.join(ROOT, "data", "traces")
RULES = ["severity", "priority", "blind", "offline", "static"]
EDGE_MIPS = {"r100": 20000, "r025": 5000}
LOCK = threading.Lock()
COUNT = {"ok": 0, "failed": 0, "skipped": 0}


def log(s):
    with LOCK:
        print(s, flush=True)


def job(stage, rule, rep, r="r025", cloud=0.01, uniform=False, escalation="off", rho=None, budget=None):
    tag = "%s_%s_%s_s%d" % (stage, rule, r, rep)
    if cloud != 0.01:
        tag += "_cf" + str(cloud).replace(".", "")
    if uniform:
        tag += "_uniform"
    if escalation == "on":
        tag += "_esc"
    if rho is not None:
        tag += "_rho" + str(rho).replace(".", "")
    if budget is not None:
        tag += "_b" + str(budget).replace(".", "")
    tiers = (os.path.join(WINDOWS, "device_tiers_rep%02d.csv" % rep) if rho is None else
             os.path.join(TRACES, "device_tiers_rho%s_d%d.csv" % (str(rho).replace(".", ""), rep)))
    return dict(stage=stage, tag=tag, rule=rule, rep=rep, mips=EDGE_MIPS[r], cloud=cloud,
                uniform=uniform, escalation=escalation, budget=budget or 0.85, tiers=tiers)


def all_jobs():
    w, j = range(12), []
    j += [job("B1", p, k, r=r) for r in EDGE_MIPS for p in RULES for k in w]
    j += [job("B2", p, k, cloud=c) for c in (0.005, 0.05, 1.0) for p in RULES for k in w]
    j += [job("B3", p, k, uniform=True) for p in RULES for k in w]
    j += [job("B4", p, k, escalation="on") for p in RULES for k in w]
    j += [job("B5", p, d, rho=rho) for rho in (0.0, 0.35, 0.7, 0.85) for p in RULES for d in range(3)]
    j += [job("C", "bounded", k) for k in w]
    j += [job("C", "priority", k, budget=b) for b in (0.7, 0.95, 1.0) for k in w]
    assert len(j) == len({x["tag"] for x in j}) == 528
    return j


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def prepare(j, w):
    """Settings folder of one worker for this configuration."""
    os.makedirs(w, exist_ok=True)
    for f in ("applications.xml", "edge_devices.xml", "simulation_parameters.properties"):
        shutil.copy(os.path.join(SETTINGS, f), w)
    if j["uniform"]:
        a = os.path.join(w, "applications.xml")
        write(a, re.sub(r"<latency>[\d.]+</latency>", "<latency>1.0</latency>", read(a)))
    s, n = read(os.path.join(SETTINGS, "edge_datacenters.xml")), 0
    for b in re.findall(r"<datacenter\b.*?</datacenter>", s, re.S):
        if float(re.search(r"<mips>([\d.]+)", b).group(1)) > 1:      # 1 MIPS marks an access point
            s = s.replace(b, re.sub(r"<mips>[\d.]+</mips>", "<mips>%d</mips>" % j["mips"], b), 1)
            n += 1
    if n != 20:
        raise RuntimeError("expected 20 edge datacentres, found %d" % n)
    write(os.path.join(w, "edge_datacenters.xml"), s)
    s = read(os.path.join(SETTINGS, "cloud.xml"))
    cores = max(1, round(int(re.search(r"<cores>(\d+)</cores>", s).group(1)) * j["cloud"]))
    write(os.path.join(w, "cloud.xml"), re.sub(r"<cores>\d+</cores>", "<cores>%d</cores>" % cores, s, count=1))


def complete(folder):
    """True if the run wrote four device counts with every class it contains."""
    f = glob.glob(os.path.join(folder, "*", "per_class.csv"))
    if len(f) != 1:
        return False
    with open(f[0], encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return {r["devices"] for r in rows} == {"1000", "2000", "3000", "4000"} and len(rows) == 12


def run(j, worker, a, classpath):
    out = os.path.join(a.runs, j["stage"], j["tag"])
    done = os.path.join(out, ".complete")
    if os.path.exists(done) and complete(out):
        COUNT["skipped"] += 1
        return
    settings, agents = os.path.join(a.work, "settings_%d" % worker), os.path.join(a.work, "agents_%d" % worker)
    prepare(j, settings)
    if not os.path.isdir(agents):
        shutil.copytree(AGENTS, agents)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    logs = os.path.join(a.runs, j["stage"], "_logs")
    os.makedirs(logs, exist_ok=True)
    logfile = os.path.join(logs, j["tag"] + ".log")
    cmd = ["java", "-Xmx" + a.heap, "-Dcondition=" + j["rule"], "-Ddevice.tiers.path=" + j["tiers"],
           "-Descalation=" + j["escalation"], "-Dbudget=%s" % j["budget"], "-cp", classpath,
           "com.github.hennas.eisim.Main", "-i", settings + "/", "-o", out, "-m", agents,
           "--seed", str(10 + 10 * j["rep"])]
    t = time.time()
    with open(logfile, "w", encoding="utf-8") as fh:
        code = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=a.project).returncode
    if code or not complete(out):
        COUNT["failed"] += 1
        log("[failed] %s, see %s" % (j["tag"], logfile))
        return
    write(done, j["tag"])
    COUNT["ok"] += 1
    log("[ok] %-36s %.1f min" % (j["tag"], (time.time() - t) / 60))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--eisim", required=True, help="EISim folder prepared with install.py")
    p.add_argument("--runs", default=os.path.join(ROOT, "runs"))
    p.add_argument("--stage", nargs="*")
    p.add_argument("--only", nargs="*", help="tags of single configurations")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--heap", default="4g")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    a.runs = os.path.abspath(a.runs)
    a.work = os.path.join(a.runs, "_work")
    a.project = os.path.join(os.path.abspath(a.eisim), "EISim")

    jobs = [j for j in all_jobs() if (not a.stage or j["stage"] in a.stage) and (not a.only or j["tag"] in a.only)]
    missing = sorted({j["tiers"] for j in jobs if not os.path.exists(j["tiers"])})
    if missing:
        raise SystemExit("missing workload files:\n" + "\n".join(missing))
    if a.dry_run:
        print("\n".join(j["tag"] for j in jobs))
        print("%d configurations" % len(jobs))
        return 0
    cp = os.path.join(a.project, "target", "classpath.txt")
    if not os.path.exists(cp):
        raise SystemExit("EISim is not prepared. Run src/simulation/install.py first.")
    classpath = os.path.join(a.project, "target", "classes") + os.pathsep + read(cp).strip()
    shutil.rmtree(a.work, ignore_errors=True)

    q = queue.Queue()
    for j in jobs:
        q.put(j)

    def work(k):
        while True:
            try:
                j = q.get_nowait()
            except queue.Empty:
                return
            try:
                run(j, k, a, classpath)
            except Exception as e:
                COUNT["failed"] += 1
                log("[failed] %s %r" % (j["tag"], e))

    threads = [threading.Thread(target=work, args=(k,), daemon=True) for k in range(a.workers)]
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        time.sleep(1)
    print("ok %(ok)d, failed %(failed)d, skipped %(skipped)d" % COUNT)
    return 1 if COUNT["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
