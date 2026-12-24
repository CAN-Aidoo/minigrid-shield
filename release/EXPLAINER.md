# Plain-language explainer

**The problem.** Many villages that the national grid does not reach get electricity from a small "minigrid": solar panels, a
battery and a diesel generator. Diesel is the expensive part, so the goal is to run the generator as little as possible. Software
that learns how to dispatch the minigrid, using reinforcement learning, can find clever ways to save fuel. But a learned controller
can also make a dangerous mistake: it can let the battery run low and only then switch the generator on. A diesel generator needs
several minutes to start. If the battery is nearly empty during those minutes, customers lose power, even though the generator
could have covered them had it been started a little earlier. We call that an *avoidable shortfall*.

**What we did.** We designed a simple safety check that sits between the learned controller and the minigrid. Before each action
it asks two questions. First, is there enough energy left in the battery to carry the worst-case demand, according to the forecast
plus its error margin, until the generator can take over? This "reserve" is one short calculation, not an optimisation, and it is a
direct generalisation of reserve rules published before; we do not claim it as a new formula. Second, if demand will exceed what the
battery's inverter can deliver while the generator is still starting, has the generator been started early enough? If either answer
is no, the check starts the generator. We showed mathematically, inside our simulation model, that this check never lets an avoidable shortfall
through while the forecast stays inside its error margin, and that the reserve cannot be made any smaller without breaking that
promise for the generator-on fallback.

Before running any experiment, we wrote down the questions, the tests and the pass/fail rules, and froze them in a public commit.
We then tested the check in a synthetic simulation, on 700 days, and again on 700 fresh days that were opened only afterwards.

**What we found.** In all 401,912 certified simulated episodes of the first stage and all 400,806 of the second, the check let no
avoidable shortfall through. Every one of the 9,508 and 9,176 test states failed when the reserve was cut by more than one step's
energy, so the reserve is not padded. The fuel story is more sobering. Our learned controllers did not use less fuel than a simple
rule-based dispatcher in the first place. With good forecasts the safety check cost almost no extra fuel and removed the learned
controllers' load shedding. With the error of a naive "same as yesterday" forecast (92 kW), the check more than doubled their fuel:
546 against 258 litres per day. The rule-based dispatcher looked cheaper there only because it left customers without power.

**What it does not show yet.** Everything here is simulation with synthetic solar and load data for one made-up plant. Nothing was
tested on a real minigrid. The proof needs a forecast that is fixed for the day and a window that covers the whole day. A comparison
with the best existing forecast-free shield, and controllers that genuinely beat the rule, are still missing. The main practical
message is that, under a safety guarantee, forecast quality is what decides the fuel bill.

**Where to read more.** The 6-page letter (`paper/main.pdf`), the 16-page extended version (`paper/extended/main_ext.pdf`), the
frozen protocol (https://github.com/CAN-Aidoo/minigrid-shield/blob/1069edc/PROTOCOL.md) and the code
(https://github.com/CAN-Aidoo/minigrid-shield). The code and data are archived at https://doi.org/10.5281/zenodo.25422336; the extended paper is at https://doi.org/10.31224/9162 (engrXiv preprint, not peer reviewed).
