"use client";

import Image from "next/image";
import { useState } from "react";
import { bridgeScaleFigures } from "./bridge-scale-evidence";
import styles from "./dhost-exhibits.module.css";

const views = ["bounce", "crossings", "shear"] as const;

export function BridgeScaleFigure() {
  const [view, setView] = useState<(typeof views)[number]>("bounce");
  const exhibit = bridgeScaleFigures[view];

  return (
    <figure className={styles.scaleFigure}>
      <div className={styles.figureChoices} role="group" aria-label="Scale comparison">
        {views.map((choice) => (
          <button
            key={choice}
            type="button"
            aria-pressed={choice === view}
            onClick={() => setView(choice)}
          >
            {bridgeScaleFigures[choice].label}
          </button>
        ))}
      </div>
      <a href={exhibit.figure.src} aria-label={`Open full-size figure, ${exhibit.label.toLowerCase()}`}>
        <Image {...exhibit.figure} alt={exhibit.figure.alt} unoptimized loading="lazy" />
        <span>Open full-size figure</span>
      </a>
      {"caption" in exhibit && (
        <figcaption className={styles.figureCaption}>
          <p>{exhibit.caption}</p>
          <p><a href={exhibit.report}>Coupled-mode methods</a>{" · "}<a href={exhibit.data}>Scan data</a></p>
        </figcaption>
      )}
    </figure>
  );
}
