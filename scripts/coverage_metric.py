"""Coverage and NEES of the particle filter, per run (honest metrics, 25 Nov 2026).
- Full covariance (runs logging "cov" = [Cee, Cen, Cnn]): NEES = d^T P^-1 d, d = (filter - truth).
  95 % ellipse: NEES <= 5.991 (chi-square, 2 dof).
- Older runs (no covariance logged): P is taken isotropic from sqrt(trace), labelled 'isotropic approx'.
- Old metric (err <= 2 sigma with sigma = sqrt(trace)) is printed for comparison; it is NOT a 2-D coverage.
Usage: python3 -I scripts/coverage_metric.py <run folder> [...]"""
import json, sys
CHI2_95_2DOF = 5.991
print("| run | cov source | old: err<=2*sqrt(trace) % | NEES<=5.99 % (route) | route median NEES | route mean NEES |")
print("|---|---|---|---|---|---|")
for run in sys.argv[1:]:
    T = [json.loads(l) for l in open(f"{run}/ticks.jsonl")]
    T = [r for r in T if r.get("pf_err") is not None and r.get("pf_sigma")]
    full = [r for r in T if r.get("cov")]
    src = "full 2x2" if len(full) > 0.9 * len(T) else "isotropic approx"
    def nees(r):
        if r.get("cov"):
            cee, cen, cnn = r["cov"]
            det = cee * cnn - cen * cen
            if det <= 0:
                return float("inf")
            dE = r["pf_E"] - r["truth_E"]; dN = r["pf_N"] - r["truth_N"]
            return (cnn * dE * dE - 2 * cen * dE * dN + cee * dN * dN) / det
        return 2 * r["pf_err"] ** 2 / (r["pf_sigma"] ** 2)
    old = [r["pf_err"] <= 2 * r["pf_sigma"] for r in T]
    rt = [r for r in T if r["phase"] == "route"]
    nr = sorted(nees(r) for r in rt)
    cov_ok = 100 * sum(1 for n in nr if n <= CHI2_95_2DOF) / max(1, len(nr))
    print(f"| {run.rstrip('/').split('/')[-1]} | {src} | {100*sum(old)/len(old):.1f} | {cov_ok:.1f} | "
          f"{nr[len(nr)//2]:.2f} | {sum(nr)/len(nr):.2f} |")
