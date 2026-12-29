import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { ConnectionBadge } from "../components/ConnectionBadge";
import { Page } from "../components/Page";
import { useQueues } from "../hooks/useQueues";
import { api, ApiError, errorMessage, type MyToken } from "../lib/api";
import styles from "./StatusPage.module.css";

const RETRY_MS = 5_000;

function headline(token: MyToken): { title: string; detail: string } {
  const { doctor } = token;
  switch (token.status) {
    case "serving":
      return { title: "It's your turn", detail: `Go to ${doctor.room} now.` };
    case "done":
      return { title: "Visit complete", detail: "Thank you for waiting." };
    case "skipped":
      return { title: "You missed your turn", detail: "Speak to reception to rejoin the queue." };
    case "waiting":
      if (!token.is_today) return { title: "This token has expired", detail: "Tokens are valid for one day only." };
      return token.people_ahead === 0
        ? { title: "You're next", detail: `Wait near ${doctor.room}.` }
        : { title: "Please wait", detail: "This page updates by itself. Keep it open or bookmark it." };
  }
}

export function StatusPage() {
  const { publicId = "" } = useParams();
  const [token, setToken] = useState<MyToken>();
  const [error, setError] = useState<{ message: string; missing: boolean }>();

  const doctorId = token?.doctor.id;
  const { snapshots, connection } = useQueues(doctorId === undefined ? [] : [doctorId]);
  const snapshot = doctorId === undefined ? undefined : snapshots[doctorId];

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;
    const load = async () => {
      try {
        const next = await api.token(publicId);
        if (cancelled) return;
        setToken(next);
        setError(undefined);
      } catch (e) {
        if (cancelled) return;
        const missing = e instanceof ApiError && (e.status === 404 || e.status === 422);
        setError({ message: errorMessage(e), missing });
        if (!missing) timer = window.setTimeout(load, RETRY_MS);
      }
    };
    void load();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [publicId, snapshot]);

  if (error?.missing) {
    return (
      <Page>
        <h1>We can't find that token</h1>
        <p className={styles.gap}>Check the link, or get a new token.</p>
        <Link to="/join">Get a token</Link>
      </Page>
    );
  }
  if (!token) return <Page>{error ? <p className="error">{error.message}</p> : <p>Loading your token…</p>}</Page>;

  const { title, detail } = headline(token);
  const waiting = token.status === "waiting" && token.is_today;
  return (
    <Page aside={<ConnectionBadge state={connection} />}>
      <article className={`${styles.ticket} ${token.status === "serving" ? styles.serving : ""}`}>
        <div className={styles.top}>
          <p>Your token</p>
          <p className={styles.number}>{token.number}</p>
          <p>
            {token.doctor.name}, {token.doctor.room}
          </p>
        </div>
        <div className={styles.stub}>
          <div aria-live="polite">
            <h1>{title}</h1>
            <p>{detail}</p>
          </div>
          {waiting && (
            <dl className={styles.facts}>
              <div>
                <dt>People ahead</dt>
                <dd>{token.people_ahead}</dd>
              </div>
              <div>
                <dt>Estimated wait</dt>
                <dd>{token.people_ahead === 0 ? "Any moment" : `${token.estimated_wait_minutes} min`}</dd>
              </div>
              <div>
                <dt>Now serving</dt>
                <dd>{snapshot?.now_serving ?? "None"}</dd>
              </div>
            </dl>
          )}
        </div>
      </article>
      {error && <p className="error">{error.message}</p>}
      {!waiting && token.status !== "serving" && (
        <p className={styles.gap}>
          <Link to="/join">Get a new token</Link>
        </p>
      )}
    </Page>
  );
}
