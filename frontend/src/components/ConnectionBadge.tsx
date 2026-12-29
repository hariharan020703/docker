import type { ConnectionState } from "../lib/queueSocket";
import styles from "./ConnectionBadge.module.css";

const LABELS: Record<ConnectionState, string> = {
  live: "Live",
  connecting: "Connecting…",
  reconnecting: "Reconnecting…",
};

export function ConnectionBadge({ state }: { state: ConnectionState }) {
  return (
    <span className={`${styles.badge} ${styles[state]}`} role="status">
      {LABELS[state]}
    </span>
  );
}
