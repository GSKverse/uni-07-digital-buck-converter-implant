# Digital Buck Converter for an Implantable Device

**Closed-loop 3.7 V → 1.8 V converter simulation: soft start, load-step response, analytic ripple and a full loss budget.**

[![Run simulation](https://github.com/GSKverse/uni-07-digital-buck-converter-implant/actions/workflows/simulate.yml/badge.svg)](https://github.com/GSKverse/uni-07-digital-buck-converter-implant/actions/workflows/simulate.yml) ![Academic](https://img.shields.io/badge/Academic-project-4338ca) ![Python](https://img.shields.io/badge/-Python-3776AB) ![Power electronics](https://img.shields.io/badge/-Power%20electronics-7c3aed) ![Control](https://img.shields.io/badge/-Control-0ea5e9) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

> **Original project: University of Massachusetts Dartmouth, graduate project.** This repository documents the original design and adds a modern, reproducible implementation of its core engineering. Sections marked *original* describe the work as built; everything else is the re-implementation written for this portfolio.

![System architecture](docs/architecture.svg)

## Overview

An implantable stimulator runs from a single Li-ion cell (about 3.7 V) but its ASIC needs a regulated
low voltage (1.8 V). A linear regulator would burn half the energy as heat, which in an implant means
both shorter battery life and a thermal limit on the enclosure. A **buck converter** is the right
answer, and for an implant the hard constraints are efficiency, component size and **no output
overshoot** that could damage the ASIC.

This repository re-implements the design as a closed-loop simulation: state-space averaging for the
power stage, a discrete PI compensator, a soft-start ramp, and a loss budget covering conduction,
switching and gate-drive losses.

### Key features

- Averaged state-space model of the buck power stage in CCM
- Discrete PI compensator with integral anti-windup
- 300 µs soft-start ramp: zero overshoot, which an implant ASIC requires
- Load-step study (5 → 40 mA) measuring undershoot and recovery
- Switching ripple from the analytic CCM formulas, not read off an averaged model
- Efficiency vs. load including gate-charge loss, which dominates at low current

## Signals

![Animated signal view](docs/signals.svg)

## How it works

**Topology.** In continuous conduction mode the ideal transfer is $V_{out} = D\,V_{in}$, so
1.8 V from 3.7 V needs D ≈ 48.6 %.

**Why 1 MHz.** Ripple scales as $1/(Lf)$ and $1/(Cf^2)$, so a high switching frequency is what makes
a 10 µH inductor and a 4.7 µF capacitor sufficient — and physical size is a first-order constraint in
an implant. The cost is switching and gate-drive loss, which the efficiency study quantifies.

**Ripple** (analytic, CCM):

$$\Delta I_L = \frac{(V_{in}-V_{out})D}{Lf_{sw}} = 92\ \text{mA p-p}, \qquad
\Delta V_{out} = \frac{\Delta I_L}{8Cf_{sw}} + \Delta I_L R_{ESR} = 5.2\ \text{mV p-p}$$

Note that the **ESR term dominates** (2.8 mV of the 5.2 mV): capacitor ESR, not capacitance, sets the
ripple here. That is the practical selection criterion.

**Why soft start.** Without it, the PI loop saturates duty at start-up and the LC tank rings: the
simulation overshoots to over 3 V, which would exceed the ASIC's absolute maximum. Ramping the
*reference* over 300 µs gives a monotonic rise with **zero overshoot**.

**Loss budget** at the 20 mA nominal load:

$$P_{cond} = I^2(R_L + D\,R_{DSon}), \quad P_{sw} = \tfrac12 V_{in} I\,t_{sw} f_{sw},
\quad P_{gate} = Q_g V_{in} f_{sw}$$

Gate-drive loss is fixed, so efficiency falls at light load — which is why implant converters often
switch to pulse-skipping in standby.

![Soft-start: monotonic rise to 1.8 V with zero overshoot, settling within ±2 % at 349 µs.](docs/startup.png)

*Soft-start: monotonic rise to 1.8 V with zero overshoot, settling within ±2 % at 349 µs.*

![Load step 5 → 40 mA: 20 mV undershoot, recovery to ±0.5 % in 55 µs.](docs/load_step.png)

*Load step 5 → 40 mA: 20 mV undershoot, recovery to ±0.5 % in 55 µs.*

![Efficiency vs. load; the fall at light load is gate-drive loss.](docs/efficiency.png)

*Efficiency vs. load; the fall at light load is gate-drive loss.*

### Serial output (115200 baud)

```text
Design: 3.7 V -> 1.8 V, 1.0 MHz, L = 10 uH, C = 4.7 uF
  start-up settling (+/-2 %) :   349.0 us (soft start 300 us)
  start-up overshoot         :     0.0 mV
  inductor current ripple    :    92.4 mA p-p (analytic)
  output voltage ripple      :     5.2 mV p-p (analytic)
  load-step undershoot       :    19.6 mV (5 -> 40 mA)
  load-step recovery         :    55.3 us
  peak efficiency            :    96.2 %
```

## Run it

```bash
pip install -r requirements.txt
python sim/buck_sim.py
```

## Verification plan

| Test | Method | Pass criterion |
|---|---|---|
| Duty in steady state | Read converged duty | ≈ V_out/V_in = 48.6 % |
| No overshoot | Run the start-up study | Overshoot = 0 mV |
| Ripple formula | Compare analytic ripple with a switched model | Within component tolerance |
| Stability | Re-run with K_p doubled | Document the onset of ringing |

## Safety & limitations

Simulation only. An implantable power supply additionally requires biocompatible packaging, single-fault safety, battery protection and compliance with ISO 14708.

## Roadmap

- [ ] Switched (non-averaged) model to show true ripple waveforms
- [ ] Pulse-skipping mode for standby efficiency
- [ ] Bode plot with gain and phase margin

## Repository layout

```text
.github/workflows/simulate.yml
.gitignore
LICENSE
README.md
docs/architecture.svg
docs/efficiency.png
docs/load_step.png
docs/signals.svg
docs/startup.png
requirements.txt
sim/buck_sim.py
```

---

**UNI-07 · Academic Project** — ⬅️ Previous: [Dual-Rail Power Supply Using the 555 Timer](https://github.com/GSKverse/uni-06-555-dual-rail-power-supply) · 🏠 [All projects](https://github.com/GSKverse) · Next: [Modular Heatmap Visualisation Framework](https://github.com/GSKverse/uni-08-modular-heatmap-framework) ➡️


<sub>© 2026 Gudipudi Sravan Kumar · MIT License</sub>
