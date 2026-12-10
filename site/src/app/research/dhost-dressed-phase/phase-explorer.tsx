"use client";

import { useState } from "react";
import phaseMaps from "./phase-maps.json";
import styles from "./phase-explorer.module.css";

const format = new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 });

function evaluate(basis: number[], phase: number) {
  const [a, b, c, d] = basis;
  const x = Math.cos(phase);
  const y = Math.sin(phase);
  return a*x**3 + b*x*x*y + c*x*y*y + d*y**3;
}

export function PhaseExplorer() {
  const [index, setIndex] = useState(0);
  const [phase, setPhase] = useState(phaseMaps[0].maps[0].held_out_phase);
  const { maps } = phaseMaps[index];
  const [shallow, early] = maps;
  const degrees = phase * 180 / Math.PI;
  const shallowExit = evaluate(shallow.basis, phase);
  const earlyExit = evaluate(early.basis, phase);

  return (
    <section className={styles.panel} aria-labelledby="phase-explorer-title">
      <h2 className={`bb-h3 ${styles.heading}`} id="phase-explorer-title">Explore the fitted phase curves</h2>
      <div className={styles.controls}>
        <label className={styles.field}>
          Wavenumber ratio
          <select value={index} onChange={(event) => setIndex(Number(event.target.value))}>
            {phaseMaps.map(({ factor }, i) => <option key={factor} value={i}>{factor.toFixed(2)}</option>)}
          </select>
        </label>
        <div className={styles.field}>
          <label htmlFor="dhost-input-phase">Input phase <output htmlFor="dhost-input-phase">{degrees.toFixed(2)}°</output></label>
          <input id="dhost-input-phase" type="range" min="0" max="180" step="0.01" value={degrees}
            aria-valuetext={`${degrees.toFixed(2)} degrees`}
            onChange={(event) => setPhase(Number(event.target.value) * Math.PI / 180)} />
        </div>
      </div>
      <div className={styles.presets}>
        <button type="button" onClick={() => setPhase(shallow.held_out_phase)}>Held-out phase</button>
        <button type="button" onClick={() => setPhase(early.roots[0])}>Earlier-start zero</button>
      </div>
      <dl className={styles.readings}>
        <div><dt>Exit at −6.5</dt><dd>{format.format(shallowExit)}</dd></div>
        <div><dt>Exit at −8</dt><dd>{format.format(earlyExit)}</dd></div>
        <div><dt>Absolute difference</dt><dd>{format.format(Math.abs(earlyExit - shallowExit))}</dd></div>
      </dl>
      <p className="bb-small">The slider evaluates the archived cubic fits.</p>
    </section>
  );
}
