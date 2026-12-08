"""PILOT - development data only, not a result. One PPO configuration, one seed, DEV scenario seeds only.
Usage: python pilot_ppo.py <total_steps> <tag> [shield]   (writes experiments/pilot_logs/<tag>.json)"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np, torch
torch.set_num_threads(1)
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize
from experiments.sim import MinigridParams, MinigridEnv, HELDOUT_SEED_MIN

TRAIN_SEEDS = list(range(0, 40))        # DEV-train
EVAL_SEEDS = list(range(50, 60))        # DEV-eval (never heldout/)
assert max(TRAIN_SEEDS + EVAL_SEEDS) < 1000 < HELDOUT_SEED_MIN
total = int(sys.argv[1]); tag = sys.argv[2]; use_shield = len(sys.argv) > 3 and sys.argv[3] == "shield"
p = MinigridParams()
log = dict(label="PILOT - development data only, not a result", tag=tag, total_steps=total, shield=use_shield, evals=[],
           train_seeds="0-39 (DEV)", eval_seeds="50-59 (DEV-eval)", torch=torch.__version__, ppo_seed=int(os.environ.get("PILOT_SEED", "0")))


def evaluate(model):
    env = MinigridEnv(p, seeds=EVAL_SEEDS, shield=False); rets = []
    for s in EVAL_SEEDS:
        o, _ = env.reset(scenario_seed=s, soc0=0.8 * p.batt_kwh); done = False; R = 0.0
        while not done:
            a, _ = model.predict(o, deterministic=True)
            o, r, _, done, _ = env.step(a); R += r
        rets.append(R)
    return float(np.mean(rets))


class CB(BaseCallback):
    def __init__(self, every): super().__init__(); self.every = every; self.next = every; self.t0 = time.perf_counter()
    def _on_step(self):
        if self.num_timesteps >= self.next:
            wall = time.perf_counter() - self.t0
            log["evals"].append(dict(steps=self.num_timesteps, wall_s=wall, eval_return_dev=evaluate(self.model)))
            self.t0 += time.perf_counter() - self.t0 - wall      # exclude eval time from training wall clock
            self.next += self.every
            json.dump(log, open(os.path.join(ROOT, "experiments/pilot_logs", tag + ".json"), "w"), indent=1)
        return True


venv = VecNormalize(DummyVecEnv([lambda: MinigridEnv(p, seeds=TRAIN_SEEDS, shield=use_shield)]), norm_obs=False, norm_reward=True)
model = PPO("MlpPolicy", venv, n_steps=2048, batch_size=256, n_epochs=5, learning_rate=3e-4, gamma=0.995, gae_lambda=0.95,
            policy_kwargs=dict(net_arch=[64, 64]), seed=int(os.environ.get("PILOT_SEED", "0")), device="cpu", verbose=0)
cb = CB(every=max(total // 20, 10000))
t0 = time.perf_counter(); model.learn(total_timesteps=total, callback=cb); wall = time.perf_counter() - t0
log.update(train_wall_s_incl_eval=wall, steps_per_s=total / wall)
json.dump(log, open(os.path.join(ROOT, "experiments/pilot_logs", tag + ".json"), "w"), indent=1)
print(tag, "done", wall, total / wall)
