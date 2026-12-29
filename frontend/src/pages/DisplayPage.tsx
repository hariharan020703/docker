import { useEffect, useState } from "react";
import { ConnectionBadge } from "../components/ConnectionBadge";
import { useDoctors } from "../hooks/useDoctors";
import { useQueues } from "../hooks/useQueues";
import type { Doctor, QueueSnapshot } from "../lib/api";
import styles from "./DisplayPage.module.css";

const CLOCK = new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit" });

function Clock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1_000);
    return () => clearInterval(timer);
  }, []);
  return <time className={styles.clock}>{CLOCK.format(now)}</time>;
}

function DoctorPanel({ doctor, queue }: { doctor: Doctor; queue?: QueueSnapshot }) {
  const serving = queue?.now_serving ?? null;
  return (
    <section className={styles.panel} aria-label={doctor.name}>
      <header>
        <h2>{doctor.name}</h2>
        <p className={styles.room}>{doctor.room}</p>
      </header>
      <div className={styles.serving} data-testid={`serving-${doctor.id}`}>
        <p>Now serving</p>
        <p key={serving} className={serving === null ? styles.idle : styles.number}>
          {serving ?? "–"}
        </p>
      </div>
      <div className={styles.next}>
        <p>Next</p>
        {queue && queue.next_tokens.length === 0 ? (
          <p className={styles.empty}>No one waiting</p>
        ) : (
          <ol data-testid={`next-${doctor.id}`}>
            {queue?.next_tokens.map((number) => <li key={number}>{number}</li>)}
          </ol>
        )}
      </div>
    </section>
  );
}

export function DisplayPage() {
  const { doctors, error } = useDoctors();
  const { snapshots, connection } = useQueues(doctors?.map((d) => d.id) ?? []);
  return (
    <main className={styles.board}>
      <header className={styles.header}>
        <h1>Token queue</h1>
        <div className={styles.meta}>
          <ConnectionBadge state={error ? "reconnecting" : connection} />
          <Clock />
        </div>
      </header>
      <div className={styles.panels}>
        {doctors?.map((doctor) => (
          <DoctorPanel key={doctor.id} doctor={doctor} queue={snapshots[doctor.id]} />
        ))}
      </div>
    </main>
  );
}
