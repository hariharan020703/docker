import { useEffect, useState } from "react";
import type { QueueSnapshot } from "../lib/api";
import { type ConnectionState, QueueSocket } from "../lib/queueSocket";

export function useQueues(doctorIds: number[]) {
  const [snapshots, setSnapshots] = useState<Record<number, QueueSnapshot>>({});
  const [states, setStates] = useState<Record<number, ConnectionState>>({});
  const key = doctorIds.join(",");

  useEffect(() => {
    const ids = key ? key.split(",").map(Number) : [];
    setStates({});
    const sockets = ids.map(
      (id) =>
        new QueueSocket(
          id,
          (snapshot) => setSnapshots((previous) => ({ ...previous, [id]: snapshot })),
          (state) => setStates((previous) => ({ ...previous, [id]: state })),
        ),
    );
    return () => sockets.forEach((socket) => socket.close());
  }, [key]);

  const all = doctorIds.map((id) => states[id] ?? "connecting");
  const connection: ConnectionState = all.includes("reconnecting")
    ? "reconnecting"
    : all.length === 0 || all.includes("connecting")
      ? "connecting"
      : "live";
  return { snapshots, connection };
}
