import type { CSSProperties } from "react";

import { Sign } from "./Sign";
import screen from "./PlanScreen.module.css";
import styles from "./Skeleton.module.css";

/** A grey shape where something will be. Say in words what is loading. */
export const Bone = ({ width = "100%", height = "1rem" }: { width?: string; height?: string }) => (
  <span className={styles.bone} style={{ width, height } as CSSProperties} aria-hidden="true" />
);

/** A whole plan on its way, in the shape it will have. */
export function PlanSkeleton({ children }: { children: string }) {
  return (
    <>
      <Sign title={children} live />
      <div className={screen.columns} aria-hidden="true">
        <div className={screen.plan}>
          {["12rem", "20rem", "14rem"].map((height) => (
            <div key={height} className={styles.card} style={{ minHeight: height }}>
              <Bone width="9rem" height="2.5rem" />
              <Bone width="90%" />
              <Bone width="65%" />
              <Bone width="75%" />
            </div>
          ))}
        </div>
        <aside>
          <div className={styles.card}>
            <Bone width="70%" height="1.5rem" />
            <Bone />
            <Bone height="3rem" />
          </div>
        </aside>
      </div>
    </>
  );
}
