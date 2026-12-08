"""Trained-policy controller for evaluation (post-hoc shielding wraps it with KindShielded). Final checkpoint, deterministic."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np
from experiments.sim import MinigridEnv


class PolicyController:
    def __init__(self, path, name="rl"):
        from stable_baselines3 import PPO
        self.model = PPO.load(path, device="cpu"); self.name = name; self.last_level = 0; self.last_info = {}
    def reset(self, env): pass
    def act(self, env):
        a, _ = self.model.policy.predict(env._obs(), deterministic=True)
        return MinigridEnv.decode(np.asarray(a, dtype=float).reshape(-1))
