import type { CSSProperties } from "react";

import { AGENTS, RESEARCH } from "@/lib/agents";

import styles from "./LinesArt.module.css";

const GAP = 34;
const MIDDLE = 130;
const SPLIT = 50;
const JOIN = 350;

/**
 * A small metro map of how the agents work: one line in, seven side by side,
 * one line out. Decoration for the road sign.
 */
export function LinesArt() {
  return (
    <svg className={styles.art} viewBox="0 0 400 260" aria-hidden="true">
      <path className={styles.trunk} d={`M0 ${MIDDLE}H${SPLIT}M${JOIN} ${MIDDLE}H400`} />
      {RESEARCH.map((agent, index) => {
        const rise = (index - (RESEARCH.length - 1) / 2) * GAP;
        const run = Math.abs(rise);
        const y = MIDDLE + rise;
        // Leaves and joins at 45 degrees, like a metro map.
        const path = rise
          ? `M${SPLIT} ${MIDDLE}l${run} ${rise}H${JOIN - run}L${JOIN} ${MIDDLE}`
          : `M${SPLIT} ${MIDDLE}H${JOIN}`;
        return (
          <g key={agent} style={{ "--agent": AGENTS[agent].line, "--order": index } as CSSProperties}>
            <path className={styles.line} d={path} pathLength={1} />
            <circle className={styles.stop} cx={(SPLIT + JOIN) / 2} cy={y} r={7} />
          </g>
        );
      })}
      <circle className={styles.hub} cx={SPLIT} cy={MIDDLE} r={11} />
      <circle className={styles.hub} cx={JOIN} cy={MIDDLE} r={11} />
    </svg>
  );
}
