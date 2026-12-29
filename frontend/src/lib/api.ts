export interface Doctor {
  id: number;
  name: string;
  specialty: string;
  room: string;
}

export type TokenStatus = "waiting" | "serving" | "done" | "skipped";

export interface QueueSnapshot {
  type: "snapshot";
  doctor: Doctor;
  service_date: string;
  now_serving: number | null;
  next_tokens: number[];
  waiting_count: number;
  average_consult_minutes: number;
}

export interface MyToken {
  public_id: string;
  number: number;
  status: TokenStatus;
  service_date: string;
  is_today: boolean;
  doctor: Doctor;
  people_ahead: number;
  estimated_wait_minutes: number;
}

export interface StaffToken {
  public_id: string;
  number: number;
  patient_name: string;
  status: TokenStatus;
  source: "online" | "walk_in";
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, options: { body?: unknown; method?: string; jwt?: string } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.jwt) headers.Authorization = `Bearer ${options.jwt}`;

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "Can't reach the clinic server. Check your connection and try again.");
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    const fallback =
      response.status === 422
        ? "Check the details you entered and try again."
        : response.status === 429
          ? "Too many attempts. Wait a minute and try again."
          : "Something went wrong on the server. Try again in a moment.";
    throw new ApiError(response.status, typeof detail === "string" ? detail : fallback);
  }
  return response.json();
}

const post = <T>(path: string, body?: unknown, jwt?: string) => request<T>(path, { method: "POST", body, jwt });

export const api = {
  doctors: () => request<Doctor[]>("/doctors"),
  join: (name: string, doctorId: number) => post<MyToken>("/tokens", { name, doctor_id: doctorId }),
  token: (publicId: string) => request<MyToken>(`/tokens/${encodeURIComponent(publicId)}`),
  login: (password: string) => post<{ access_token: string }>("/staff/login", { password }),
  staffTokens: (jwt: string, doctorId: number) => request<StaffToken[]>(`/staff/doctors/${doctorId}/tokens`, { jwt }),
  callNext: (jwt: string, doctorId: number) => post<StaffToken>(`/staff/doctors/${doctorId}/call-next`, undefined, jwt),
  addWalkIn: (jwt: string, doctorId: number, name: string) =>
    post<StaffToken>(`/staff/doctors/${doctorId}/walk-ins`, { name }, jwt),
  tokenAction: (jwt: string, publicId: string, action: "done" | "skip" | "recall") =>
    post<StaffToken>(`/staff/tokens/${publicId}/${action}`, undefined, jwt),
};

export const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong. Try again.";
