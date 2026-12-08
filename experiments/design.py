"""Frozen design constants (PROTOCOL sections 3-4), single source for the rig. Numbers come from analysis/design_calibration.json
(MEASURED on calibration days 300-399); V18 checks them against the file and against the PROTOCOL text."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CAL = json.load(open(os.path.join(ROOT, "analysis", "design_calibration.json")))
EPS_LEVELS_KW = tuple(_CAL["anchors"]["eps_levels_kw"])          # (0, 13, 53, 92)
D_LEVELS = tuple(_CAL["d_levels"])                                # (2, 6)
KAPPA_LEVELS = tuple(_CAL["kappa_levels"])                        # (1.2, 1.0, 0.5)
N_MAX_KW = _CAL["history_bounds"]["N_max_kw"]
R_MAX_KW = _CAL["history_bounds"]["r_max_kw_per_step"]
CELLS = [(k, e, d) for k in KAPPA_LEVELS for e in EPS_LEVELS_KW for d in D_LEVELS]   # 24 cells (kappa, eps_kw, d)

# seed sets (section 3 table); scenario seed = day
DEV_TRAIN = range(0, 200); DEV_EVAL = range(200, 250); SPARE = range(250, 300); CALIB = range(300, 400)
EVAL_A = range(500, 600); EVAL_B = range(800, 1000); EVAL_C = range(2000, 2400)       # DP3 sizing: 700 evaluation days in all
Q2_P3 = range(600, 620); TIMING = range(700, 710)
HELD = range(1_000_000, 1_000_700); HELD_Q2 = range(1_001_000, 1_001_020)   # DP3 sizing: 700 held-out days, Q2 moved
PPO_SEEDS = tuple(range(11, 19)); INLOOP_SEEDS = tuple(range(11, 16)); RESERVE_SEEDS = (19, 20); RANDOM_SEEDS = tuple(range(21, 26))
BOOT_SEED = 20261208; ORDER_SEED = 1208
TRAIN_STEPS = 1_500_000


def cell_params(kappa, eps_kw, d, **kw):
    from experiments.sim import MinigridParams
    return MinigridParams().but(kappa=kappa, eps_frac=eps_kw / 100.0, d_steps=d, **kw)     # load_peak 100 kW: eps_frac = eps_kw/100
