"""Provenance manifest for every scored run. Call manifest(seed=..., cell=...) and store it inside each result file."""
import datetime, glob, hashlib, json, os, platform, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def manifest(seed=None, cell=None, extra=None):
    m = {
        "time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "cell": cell, "seed": seed,
        "git_commit": _run("git", "-C", ROOT, "rev-parse", "HEAD"),
        "git_dirty": bool(_run("git", "-C", ROOT, "status", "--porcelain")),
        "host": platform.node(), "os": platform.platform(), "machine": platform.machine(),
        "cpu": _run("sh", "-c", "lscpu 2>/dev/null | grep 'Model name' | cut -d: -f2") or platform.processor(),
        "python": sys.version.split()[0],
        "governor": _run("sh", "-c", "cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null"),
        "loadavg": os.getloadavg() if hasattr(os, "getloadavg") else None,
        "packages": _run(sys.executable, "-m", "pip", "freeze").splitlines()[:200],
    }
    m["file_sha256"] = {os.path.relpath(f, ROOT): hashlib.sha256(open(f, "rb").read()).hexdigest()
                         for f in sorted(glob.glob(os.path.join(ROOT, "experiments", "sim", "*.py")) + glob.glob(os.path.join(ROOT, "experiments", "*.py")) + [os.path.join(ROOT, "analysis", "design_calibration.json")])}
    if extra:
        m.update(extra)
    return m


if __name__ == "__main__":
    print(json.dumps(manifest(), indent=1))
