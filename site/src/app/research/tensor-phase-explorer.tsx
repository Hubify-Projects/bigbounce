"use client";

import { useEffect, useRef, useState } from "react";
import styles from "./tensor-phase.module.css";

type PhaseCase = { entry_ratio: number; coefficients: readonly (readonly number[])[]; antinodeDisplayFloor: number };

export function TensorPhaseExplorer({ cases }: { cases: readonly PhaseCase[] }) {
  const [caseIndex, setCaseIndex] = useState(cases.length - 1);
  const [phase, setPhase] = useState(45);
  const canvas = useRef<HTMLCanvasElement>(null);
  const x = phase === 90 || phase === -90 ? 0 : Math.cos(phase * Math.PI / 180);
  const y = Math.sin(phase * Math.PI / 180);
  const selected = cases[caseIndex];
  const [fundamental, third] = selected.coefficients.reduce(
    ([one, three], [a, b], index) => {
      const weight = x ** (3 - index) * y ** index;
      return [one + weight * a, three + weight * b];
    },
    [0, 0],
  );
  const antinode = fundamental + third;

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext("2d");
    if (!element || !context) return;
    const draw = () => {
      const { width, height } = element.getBoundingClientRect();
      if (!width || !height) return;
      const resolution = window.devicePixelRatio || 1;
      element.width = Math.round(width * resolution);
      element.height = Math.round(height * resolution);
      context.setTransform(resolution, 0, 0, resolution, 0, 0);
      const style = getComputedStyle(element);
      const left = 19;
      const right = width - 19;
      const middle = (height - 22) / 2;
      const extent = Math.max(Math.abs(fundamental) + Math.abs(third), 1e-30);
      const correctionY = (coefficient: number) => middle - (middle - 10) * coefficient / extent;

      context.strokeStyle = style.getPropertyValue("--border-strong").trim();
      context.lineWidth = 1;
      context.beginPath();
      context.moveTo(left, middle);
      context.lineTo(right, middle);
      context.stroke();

      context.strokeStyle = style.getPropertyValue("--accent-ink").trim();
      context.lineWidth = 2;
      context.beginPath();
      for (let i = 0; i <= 180; i++) {
        const angle = Math.PI * i / 90;
        const px = left + (right - left) * i / 180;
        const py = correctionY(fundamental * Math.cos(angle) + third * Math.cos(3 * angle));
        if (i === 0) context.moveTo(px, py);
        else context.lineTo(px, py);
      }
      context.stroke();
      context.fillStyle = style.getPropertyValue("--accent-ink").trim();
      context.beginPath();
      context.arc(left, correctionY(antinode), 3.5, 0, 2 * Math.PI);
      context.fill();

      context.fillStyle = style.getPropertyValue("--text-secondary").trim();
      context.font = "12px system-ui";
      context.textAlign = "center";
      for (const [fraction, label] of [[0, "0"], [0.5, "π"], [1, "2π"]] as const) {
        context.fillText(label, left + fraction * (right - left), height - 8);
      }
    };
    const observer = new ResizeObserver(draw);
    const scheme = window.matchMedia("(prefers-color-scheme: dark)");
    observer.observe(element);
    scheme.addEventListener("change", draw);
    draw();
    return () => {
      observer.disconnect();
      scheme.removeEventListener("change", draw);
    };
  }, [antinode, fundamental, third]);

  return (
    <div className={styles.explorer}>
      <div className={styles.controls}>
        <label>
          Incoming phase <output>{phase}°</output>
          <input type="range" min="-90" max="90" step="1" value={phase}
            onChange={(event) => setPhase(Number(event.target.value))}
            aria-label="Incoming tensor phase" aria-valuetext={`${phase} degrees`} />
        </label>
        <label>
          Incoming K / |H|
          <select value={caseIndex} onChange={(event) => setCaseIndex(Number(event.target.value))}>
            {cases.map(({ entry_ratio }, index) =>
              <option value={index} key={entry_ratio}>{entry_ratio.toFixed(2)}</option>)}
          </select>
        </label>
      </div>
      <div className={styles.presets}>
        <button type="button" onClick={() => setPhase(0)} aria-pressed={phase === 0}>Displacement only</button>
        <button type="button" onClick={() => setPhase(90)} aria-pressed={phase === 90}>Velocity only</button>
      </div>
      <figure className={styles.waveform}>
        <canvas ref={canvas} role="img" aria-label="Cubic tensor waveform correction across one spatial period. The left dot marks the antinode." />
        <figcaption>Spatial phase kz. Vertical scale follows the selected phase.</figcaption>
      </figure>
      <dl className={styles.readout} aria-label="Outgoing cubic amplitude coefficients">
        <div><dt>Fundamental</dt><dd>{fundamental.toExponential(4)}</dd></div>
        <div><dt>Third harmonic</dt><dd>{third.toExponential(4)}</dd></div>
        <div><dt>Antinode sum</dt><dd>{Math.abs(antinode) < selected.antinodeDisplayFloor ? "≈ 0" : antinode.toExponential(4)}</dd></div>
      </dl>
    </div>
  );
}
