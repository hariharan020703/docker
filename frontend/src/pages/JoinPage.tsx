import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";
import { ConnectionBadge } from "../components/ConnectionBadge";
import { Page } from "../components/Page";
import { useDoctors } from "../hooks/useDoctors";
import { useQueues } from "../hooks/useQueues";
import { api, errorMessage } from "../lib/api";
import styles from "./JoinPage.module.css";

export function JoinPage() {
  const navigate = useNavigate();
  const { doctors, error: loadError } = useDoctors();
  const { snapshots, connection } = useQueues(doctors?.map((d) => d.id) ?? []);
  const [name, setName] = useState("");
  const [doctorId, setDoctorId] = useState<number>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return setError("Enter the patient's name.");
    if (doctorId === undefined) return setError("Choose a doctor.");
    setBusy(true);
    setError(undefined);
    try {
      const token = await api.join(name.trim(), doctorId);
      navigate(`/status/${token.public_id}`);
    } catch (e) {
      setError(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <Page aside={<ConnectionBadge state={connection} />}>
      <h1>Get your token</h1>
      <form onSubmit={submit} className={styles.form} noValidate>
        <label className={styles.field}>
          <span>Patient name</span>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={80}
            autoComplete="name"
          />
        </label>

        <fieldset className={styles.doctors}>
          <legend>Doctor</legend>
          {loadError && <p className="error">{loadError}</p>}
          {!doctors && !loadError && <p className="muted">Loading doctors…</p>}
          {doctors?.map((doctor) => {
            const waiting = snapshots[doctor.id]?.waiting_count;
            return (
              <label key={doctor.id} className={styles.doctor}>
                <input
                  type="radio"
                  name="doctor"
                  checked={doctorId === doctor.id}
                  onChange={() => setDoctorId(doctor.id)}
                />
                <span className={styles.who}>
                  <strong>{doctor.name}</strong>
                  <span className="muted">
                    {doctor.specialty}, {doctor.room}
                  </span>
                </span>
                {waiting !== undefined && <span className={styles.waiting}>{waiting} waiting</span>}
              </label>
            );
          })}
        </fieldset>

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button className="primary" disabled={busy || !doctors}>
          {busy ? "Getting your token…" : "Get token"}
        </button>
      </form>
    </Page>
  );
}
