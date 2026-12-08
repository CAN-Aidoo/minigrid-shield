"""One PPO training job (PROTOCOL section 3, controller 3 and 6). Final checkpoint only; DEV-eval curve logged, never used to select.
python3 train.py <kappa> <eps_kw> <d> <seed> <kind: none|rstar|ff> <steps> <outdir>   -> <outdir>/policy.zip + job.json"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def train(kappa, eps_kw, d, seed, kind, steps, outdir, eval_every=None, train_seeds=None, eval_seeds=None, quiet=True):
    import numpy as np, torch
    torch.set_num_threads(1)
    from stable_baselines3 import PPO
    from stable_baselines3.common.callbacks import BaseCallback
    from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize
    from experiments.sim import MinigridEnv
    from experiments import design, provenance
    p = design.cell_params(kappa, eps_kw, d)
    train_seeds = list(train_seeds if train_seeds is not None else design.DEV_TRAIN)
    eval_seeds = list(eval_seeds if eval_seeds is not None else design.DEV_EVAL)[:10]
    assert max(train_seeds + eval_seeds) < 300, "training uses DEV days only"
    os.makedirs(outdir, exist_ok=True)
    log = dict(label="DEVELOPMENT training job (pilot), not a result", kappa=kappa, eps_kw=eps_kw, d=d, seed=seed, kind=kind, steps=steps,
               evals=[], manifest=provenance.manifest(seed=seed, cell=dict(kappa=kappa, eps_kw=eps_kw, d=d, kind=kind)))
    def evaluate(model):
        env = MinigridEnv(p, seeds=eval_seeds); R = []; F = []
        for s in eval_seeds:
            o, _ = env.reset(scenario_seed=s, soc0=0.8 * p.batt_kwh); done = False; r_tot = 0.0
            while not done:
                a, _ = model.predict(o, deterministic=True); o, r, _, done, _ = env.step(a); r_tot += r
            R.append(r_tot); F.append(env.tot["fuel"])
        return float(np.mean(R)), float(np.mean(F))
    class CB(BaseCallback):
        def __init__(self, every): super().__init__(); self.every = every; self.next = every
        def _on_step(self):
            if self.num_timesteps >= self.next:
                r, f = evaluate(self.model); log["evals"].append(dict(steps=self.num_timesteps, eval_return_dev=r, eval_fuel_dev=f)); self.next += self.every
            return True
    venv = VecNormalize(DummyVecEnv([lambda: MinigridEnv(p, seeds=train_seeds, shield=(kind != "none"), shield_kind=kind if kind != "none" else "rstar")]),
                        norm_obs=False, norm_reward=True)
    model = PPO("MlpPolicy", venv, n_steps=2048, batch_size=256, n_epochs=5, learning_rate=3e-4, gamma=0.995, gae_lambda=0.95,
                policy_kwargs=dict(net_arch=[64, 64]), seed=seed, device="cpu", verbose=0)
    t0 = time.perf_counter()
    model.learn(total_timesteps=steps, callback=CB(eval_every) if eval_every else None)
    log["train_wall_s"] = time.perf_counter() - t0; log["steps_per_s"] = steps / log["train_wall_s"]
    model.save(os.path.join(outdir, "policy.zip"))
    log["final_eval_dev"] = dict(zip(("return", "fuel"), evaluate(model)))
    json.dump(log, open(os.path.join(outdir, "job.json"), "w"), indent=1)
    return log


if __name__ == "__main__":
    k, e, d, s, kind, steps, out = sys.argv[1:8]
    print(json.dumps({k_: v for k_, v in train(float(k), float(e), int(d), int(s), kind, int(float(steps)), out).items() if k_ != "manifest"}))
