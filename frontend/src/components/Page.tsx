import type { ReactNode } from "react";
import styles from "./Page.module.css";

export function Page({ aside, wide, children }: { aside?: ReactNode; wide?: boolean; children: ReactNode }) {
  return (
    <div className={`${styles.page} ${wide ? styles.wide : ""}`}>
      <header className={styles.header}>
        <span className={styles.brand}>QueueLive</span>
        {aside}
      </header>
      <main>{children}</main>
    </div>
  );
}
