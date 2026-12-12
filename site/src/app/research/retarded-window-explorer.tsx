"use client";

import { useState } from "react";
import styles from "./tensor-phase.module.css";

type Window = {
  fraction_of_each_clock_leg: number;
  intervals: { window: string; weighted_source: number }[];
};

export function RetardedWindowExplorer({ windows }: { windows: Window[] }) {
  const [selected, setSelected] = useState(1);
  const intervals = windows[selected].intervals;
  const total = intervals.reduce((sum, interval) => sum + interval.weighted_source, 0);

  return (
    <div className={styles.explorer}>
      <div className={styles.controls}>
        <label className={styles.windowLabel}>
          Near-bounce window
          <select value={selected} onChange={(event) => setSelected(Number(event.target.value))}>
            {windows.map(({ fraction_of_each_clock_leg: fraction }, index) => (
              <option key={fraction} value={index}>{Math.round(100 * fraction)}% of each clock leg</option>
            ))}
          </select>
        </label>
      </div>
      <dl className={`${styles.readout} ${styles.windowReadout}`} aria-live="polite">
        {intervals.map(({ window, weighted_source: contribution }) => (
          <div key={window}>
            <dt className={styles.windowName}>{window}</dt>
            <dd>{(100 * contribution / total).toFixed(1)}%</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
