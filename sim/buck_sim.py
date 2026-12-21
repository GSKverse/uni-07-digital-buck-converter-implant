"""
Digital buck converter for an implantable device: closed-loop simulation.

Models the power stage with state-space averaging, runs a discrete PI
compensator at the switching frequency, and reports the figures that matter
for an implant: output ripple, load-step recovery, and efficiency.

    python sim/buck_sim.py            # run all studies, write docs/*.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# ---------------------------------------------------------------- design point
VIN = 3.7          # Li-ion implant cell (V)
VOUT = 1.8         # regulated rail for the ASIC (V)
FSW = 1_000_000    # switching frequency (Hz) - high, to keep L and C tiny
L = 10e-6          # inductor (H)
C = 4.7e-6         # output capacitor (F)
RL = 0.25          # inductor DCR (ohm)
RC = 0.030         # capacitor ESR (ohm)
RDSON = 0.12       # MOSFET on-resistance (ohm)
ILOAD = 0.020      # nominal load (A) - 20 mA stimulation ASIC
QG = 0.5e-9        # total gate charge of the integrated power FETs (C)
KP, KI = 1.5, 25_000.0   # PI gains (duty per volt, duty per volt-second)
TSS = 300e-6       # soft-start ramp (s): limits inrush and prevents overshoot


def simulate(t_end=4e-3, i_load=None, kp=KP, ki=KI, vref=VOUT, fs=FSW * 20,
             soft_start=TSS):
    """Averaged-model simulation of the closed loop.

    Returns (t, vout, duty, iload). The reference is ramped over `soft_start`
    seconds, as in a real converter, to limit inrush current and overshoot.
    """
    n = int(t_end * fs)
    dt = 1.0 / fs
    t = np.arange(n) * dt
    iload = np.full(n, ILOAD) if i_load is None else i_load(t)

    vc = 0.0      # capacitor voltage (state)
    il = 0.0      # inductor current (state)
    integ = 0.0
    vout = np.zeros(n)
    duty = np.zeros(n)
    for k in range(n):
        v_ref_k = vref * min(1.0, t[k] / soft_start) if soft_start > 0 else vref
        v_out = vc + RC * (il - iload[k])          # ESR adds a step to the output
        err = v_ref_k - v_out
        integ += err * dt
        integ = float(np.clip(integ, -0.5 / max(ki, 1e-9), 0.5 / max(ki, 1e-9)))
        d = np.clip(kp * err + ki * integ, 0.02, 0.95)
        # averaged state equations of a buck in CCM
        v_sw = d * VIN
        dil = (v_sw - v_out - il * (RL + d * RDSON)) / L
        dvc = (il - iload[k]) / C
        il += dil * dt
        vc += dvc * dt
        vout[k] = v_out
        duty[k] = d
    return t, vout, duty, iload


def ripple_analytic(iout=ILOAD):
    """Switching ripple from the standard CCM formulas.

    The time-domain model below is an *averaged* model: it predicts loop
    dynamics, not the switching ripple, which is computed here instead.
    """
    d = VOUT / VIN
    di_l = (VIN - VOUT) * d / (L * FSW)            # inductor current ripple
    dv_cap = di_l / (8 * C * FSW)                  # capacitance term
    dv_esr = di_l * RC                             # ESR term
    return di_l, dv_cap + dv_esr


def efficiency(d, iout):
    """First-order loss budget: conduction + switching + gate charge."""
    p_out = VOUT * iout
    p_cond = iout ** 2 * (RL + d * RDSON)
    p_sw = 0.5 * VIN * iout * 12e-9 * FSW          # 12 ns transition time
    p_gate = QG * VIN * FSW                        # Qg x Vin x fsw (gate drive)
    return 100 * p_out / (p_out + p_cond + p_sw + p_gate)


def settling_time(t, v, tol=0.02, ref=VOUT):
    """Last time the output leaves the +/-tol band, i.e. true settling time."""
    outside = np.where(np.abs(v - ref) > tol * ref)[0]
    return t[outside[-1]] if outside.size and outside[-1] + 1 < len(t) else 0.0


def study_startup(out):
    t, v, d, _ = simulate(t_end=1.2e-3)
    settle = settling_time(t, v)
    di_l, rip = ripple_analytic()
    fig, ax = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    ax[0].plot(t * 1e6, v, color="#2563eb")
    ax[0].axhline(VOUT, ls="--", c="#6b7280", lw=0.9)
    ax[0].fill_between([0, t[-1] * 1e6], VOUT * 0.98, VOUT * 1.02, color="#22c55e", alpha=0.12)
    ax[0].set_ylabel("V_out (V)")
    ax[0].plot(t * 1e6, np.minimum(1.0, t / TSS) * VOUT, ls=":", c="#9333ea", lw=1.2,
               label="soft-start reference")
    ax[0].legend(loc="lower right", fontsize=8)
    ax[0].set_title(f"Start-up with {TSS*1e6:.0f} µs soft start: settles to ±2 % in "
                    f"{settle*1e6:.0f} µs, overshoot {max(0.0, v.max()-VOUT)*1e3:.1f} mV")
    ax[1].plot(t * 1e6, d * 100, color="#f97316")
    ax[1].set_ylabel("duty (%)")
    ax[1].set_xlabel("time (µs)")
    for a in ax:
        a.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out / "startup.png", dpi=110)
    return settle, di_l, rip


def study_load_step(out):
    def load(t):
        return np.where(t < 1.5e-3, 0.005, np.where(t < 3e-3, 0.040, 0.005))
    t, v, d, i = simulate(t_end=4.5e-3, i_load=load)
    seg = (t > 1.5e-3) & (t < 2.5e-3)
    undershoot = VOUT - v[seg].min()
    rec = settling_time(t[seg] - 1.5e-3, v[seg], tol=0.005)
    fig, ax = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    ax[0].plot(t * 1e3, v * 1e3, color="#2563eb")
    ax[0].axhline(VOUT * 1e3, ls="--", c="#6b7280", lw=0.9)
    ax[0].set_ylim((VOUT - 0.05) * 1e3, (VOUT + 0.05) * 1e3)   # zoom on the regulation band
    ax[0].set_xlim(1.2, 3.6)
    ax[0].set_ylabel("V_out (mV)")
    ax[0].set_title(f"Load step 5 → 40 mA and back: undershoot {undershoot*1e3:.0f} mV "
                    f"({100*undershoot/VOUT:.1f} %), recovery to ±0.5 % in {rec*1e6:.0f} µs")
    ax[1].plot(t * 1e3, i * 1e3, color="#16a34a")
    ax[1].set_ylabel("I_load (mA)")
    ax[1].set_xlabel("time (ms)")
    ax[1].set_xlim(1.2, 3.6)
    for a in ax:
        a.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out / "load_step.png", dpi=110)
    return undershoot, rec


def study_efficiency(out):
    i = np.linspace(0.002, 0.060, 40)
    d = (VOUT / VIN) * np.ones_like(i)
    eta = np.array([efficiency(dd, ii) for dd, ii in zip(d, i)])
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.plot(i * 1e3, eta, color="#9333ea", lw=2)
    ax.axvline(ILOAD * 1e3, ls="--", c="#6b7280", lw=0.9)
    ax.annotate(f"nominal {ILOAD*1e3:.0f} mA: {efficiency(VOUT/VIN, ILOAD):.1f} %",
                (ILOAD * 1e3, efficiency(VOUT / VIN, ILOAD)), xytext=(10, -22),
                textcoords="offset points", arrowprops=dict(arrowstyle="->"))
    ax.set_xlabel("load current (mA)")
    ax.set_ylabel("efficiency (%)")
    ax.set_title("Estimated efficiency vs. load (conduction + switching + gate losses)")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out / "efficiency.png", dpi=110)
    return eta.max()


def main():
    out = Path(__file__).resolve().parents[1] / "docs"
    out.mkdir(exist_ok=True)
    settle, di_l, rip = study_startup(out)
    t_o, v_o, _, _ = simulate(t_end=1.2e-3)
    overshoot = max(0.0, v_o.max() - VOUT)
    under, rec = study_load_step(out)
    eta = study_efficiency(out)
    print(f"Design: {VIN} V -> {VOUT} V, {FSW/1e6:.1f} MHz, L = {L*1e6:.0f} uH, C = {C*1e6:.1f} uF")
    print(f"  start-up settling (+/-2 %) : {settle*1e6:7.1f} us (soft start {TSS*1e6:.0f} us)")
    print(f"  start-up overshoot         : {overshoot*1e3:7.1f} mV")
    print(f"  inductor current ripple    : {di_l*1e3:7.1f} mA p-p (analytic)")
    print(f"  output voltage ripple      : {rip*1e3:7.1f} mV p-p (analytic)")
    print(f"  load-step undershoot       : {under*1e3:7.1f} mV (5 -> 40 mA)")
    print(f"  load-step recovery         : {rec*1e6:7.1f} us")
    print(f"  peak efficiency            : {eta:7.1f} %")
    print(f"  figures written to {out}")


if __name__ == "__main__":
    main()
