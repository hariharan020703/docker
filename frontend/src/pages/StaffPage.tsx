import { type FormEvent, useCallback, useEffect, useState } from "react";
import { ConnectionBadge } from "../components/ConnectionBadge";
import { Page } from "../components/Page";
import { useDoctors } from "../hooks/useDoctors";
import { useQueues } from "../hooks/useQueues";
import { api, ApiError, errorMessage, type StaffToken } from "../lib/api";
import styles from "./StaffPage.module.css";

const JWT_KEY = "queuelive.staff";

export function StaffPage() {
  const [jwt, setJwt] = useState(() => sessionStorage.getItem(JWT_KEY));
  const signOut = useCallback(() => {
    sessionStorage.removeItem(JWT_KEY);
    setJwt(null);
  }, []);

  if (!jwt) {
    return (
      <Login
        onLogin={(token) => {
          sessionStorage.setItem(JWT_KEY, token);
          setJwt(token);
        }}
      />
    );
  }
  return <Console jwt={jwt} onSignOut={signOut} />;
}

function Login({ onLogin }: { onLogin: (jwt: string) => void }) {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      onLogin((await api.login(password)).access_token);
    } catch (e) {
      setError(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <Page>
      <h1>Staff sign in</h1>
      <form onSubmit={submit} className={styles.login}>
        <label>
          <span>Password</span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </Page>
  );
}

function Console({ jwt, onSignOut }: { jwt: string; onSignOut: () => void }) {
  const { doctors, error: loadError } = useDoctors();
  const [selected, setSelected] = useState<number>();
  const doctorId = selected ?? doctors?.[0]?.id;
  const { snapshots, connection } = useQueues(doctorId === undefined ? [] : [doctorId]);
  const snapshot = doctorId === undefined ? undefined : snapshots[doctorId];

  const [list, setList] = useState<{ doctorId: number; tokens: StaffToken[] }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [walkIn, setWalkIn] = useState("");
  const [added, setAdded] = useState<StaffToken>();
  const [revision, setRevision] = useState(0);

  const fail = useCallback(
    (e: unknown) => {
      if (e instanceof ApiError && e.status === 401) onSignOut();
      else setError(errorMessage(e));
    },
    [onSignOut],
  );

  useEffect(() => {
    if (doctorId === undefined) return;
    let cancelled = false;
    api.staffTokens(jwt, doctorId).then(
      (tokens) => !cancelled && setList({ doctorId, tokens }),
      (e) => !cancelled && fail(e),
    );
    return () => {
      cancelled = true;
    };
  }, [jwt, doctorId, snapshot, revision, fail]);

  async function run<T>(action: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    setError(undefined);
    setAdded(undefined);
    try {
      return await action();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
      setRevision((n) => n + 1);
    }
  }

  async function addWalkIn(event: FormEvent) {
    event.preventDefault();
    const name = walkIn.trim();
    if (!name || doctorId === undefined) return;
    const token = await run(() => api.addWalkIn(jwt, doctorId, name));
    if (token) {
      setWalkIn("");
      setAdded(token);
    }
  }

  const tokens = list && list.doctorId === doctorId ? list.tokens : [];
  const byStatus = (status: StaffToken["status"]) => tokens.filter((t) => t.status === status);
  const serving = byStatus("serving")[0];
  const waiting = byStatus("waiting");
  const skipped = byStatus("skipped");
  const act = (token: StaffToken, action: "done" | "skip" | "recall") =>
    void run(() => api.tokenAction(jwt, token.public_id, action));

  return (
    <Page
      wide
      aside={
        <div className={styles.aside}>
          <ConnectionBadge state={connection} />
          <button onClick={onSignOut}>Sign out</button>
        </div>
      }
    >
      <h1 className={styles.visuallyHidden}>Staff queue control</h1>
      {loadError && <p className="error">{loadError}</p>}
      <div className={styles.tabs} role="group" aria-label="Doctor">
        {doctors?.map((doctor) => (
          <button
            key={doctor.id}
            aria-pressed={doctor.id === doctorId}
            onClick={() => {
              setSelected(doctor.id);
              setError(undefined);
              setAdded(undefined);
            }}
          >
            {doctor.name}
          </button>
        ))}
      </div>

      <section className={styles.current} aria-label="Now serving">
        <div>
          <p>Now serving</p>
          {serving ? (
            <p className={styles.patient}>
              <span className={styles.big}>{serving.number}</span>
              <span>{serving.patient_name}</span>
            </p>
          ) : (
            <p className={styles.patient}>No one</p>
          )}
        </div>
        <div className={styles.actions}>
          {serving ? (
            <>
              <button className="primary" disabled={busy} onClick={() => act(serving, "done")}>
                Mark done
              </button>
              <button disabled={busy} onClick={() => act(serving, "skip")}>
                Skip
              </button>
            </>
          ) : (
            <button
              className="primary"
              disabled={busy || waiting.length === 0 || doctorId === undefined}
              onClick={() => doctorId !== undefined && void run(() => api.callNext(jwt, doctorId))}
            >
              Call next
            </button>
          )}
        </div>
      </section>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <div className={styles.columns}>
        <section>
          <h2>Waiting ({waiting.length})</h2>
          {waiting.length === 0 && <p className="muted">No one is waiting. Add a walk-in to start.</p>}
          <ul>
            {waiting.map((token) => (
              <TokenRow key={token.public_id} token={token}>
                <button disabled={busy} onClick={() => act(token, "skip")} aria-label={`Skip token ${token.number}`}>
                  Skip
                </button>
              </TokenRow>
            ))}
          </ul>
        </section>
        <div className={styles.side}>
          <section>
            <h2>Add walk-in</h2>
            <form onSubmit={addWalkIn} className={styles.walkIn}>
              <input
                type="text"
                aria-label="Walk-in patient name"
                placeholder="Patient name"
                value={walkIn}
                maxLength={80}
                onChange={(e) => setWalkIn(e.target.value)}
              />
              <button disabled={busy || !walkIn.trim()}>Add</button>
            </form>
            <p role="status">{added && `${added.patient_name} has token ${added.number}.`}</p>
          </section>
          <section>
            <h2>Skipped ({skipped.length})</h2>
            {skipped.length === 0 && <p className="muted">Skipped patients appear here so you can recall them.</p>}
            <ul>
              {skipped.map((token) => (
                <TokenRow key={token.public_id} token={token}>
                  <button
                    disabled={busy}
                    onClick={() => act(token, "recall")}
                    aria-label={`Recall token ${token.number}`}
                  >
                    Recall
                  </button>
                </TokenRow>
              ))}
            </ul>
          </section>
          <p className="muted">{byStatus("done").length} seen today</p>
        </div>
      </div>
    </Page>
  );
}

function TokenRow({ token, children }: { token: StaffToken; children: React.ReactNode }) {
  return (
    <li className={styles.row}>
      <span className={styles.rowNumber}>{token.number}</span>
      <span className={styles.rowName}>
        {token.patient_name}
        {token.source === "walk_in" && <span className="muted"> (walk-in)</span>}
      </span>
      {children}
    </li>
  );
}
