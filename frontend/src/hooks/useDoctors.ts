import { useEffect, useState } from "react";
import { api, type Doctor, errorMessage } from "../lib/api";

const RETRY_MS = 5_000;

export function useDoctors() {
  const [doctors, setDoctors] = useState<Doctor[]>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;
    const load = async () => {
      try {
        const result = await api.doctors();
        if (cancelled) return;
        setDoctors(result);
        setError(undefined);
      } catch (e) {
        if (cancelled) return;
        setError(errorMessage(e));
        timer = window.setTimeout(load, RETRY_MS);
      }
    };
    void load();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, []);

  return { doctors, error };
}
