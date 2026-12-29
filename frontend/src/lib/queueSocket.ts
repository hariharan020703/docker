import type { QueueSnapshot } from "./api";

export type ConnectionState = "connecting" | "live" | "reconnecting";

const BASE_DELAY = 1_000;
const MAX_DELAY = 30_000;
const PING_EVERY = 20_000;
const PONG_WITHIN = 8_000;
const UNKNOWN_DOCTOR = 4404;

export function backoffDelay(attempt: number, random = Math.random()): number {
  return Math.min(MAX_DELAY, BASE_DELAY * 2 ** attempt) * (0.5 + random / 2);
}

export class QueueSocket {
  private socket?: WebSocket;
  private attempt = 0;
  private closed = false;
  private retryTimer?: number;
  private pingTimer?: number;
  private pongTimer?: number;

  constructor(
    private readonly doctorId: number,
    private readonly onSnapshot: (snapshot: QueueSnapshot) => void,
    private readonly onState: (state: ConnectionState) => void,
  ) {
    window.addEventListener("online", this.wake);
    document.addEventListener("visibilitychange", this.wake);
    this.open();
  }

  close() {
    this.closed = true;
    window.removeEventListener("online", this.wake);
    document.removeEventListener("visibilitychange", this.wake);
    clearTimeout(this.retryTimer);
    this.drop();
  }

  private open() {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${scheme}://${location.host}/ws/queue/${this.doctorId}`);
    this.socket = socket;
    this.expectReply();

    socket.onmessage = (event) => {
      clearTimeout(this.pongTimer);
      const message = JSON.parse(event.data);
      if (message.type !== "snapshot") return;
      this.attempt = 0;
      this.onState("live");
      this.onSnapshot(message);
    };
    socket.onopen = () => {
      this.pingTimer = window.setInterval(this.ping, PING_EVERY);
    };
    socket.onclose = (event) => {
      if (event.code === UNKNOWN_DOCTOR) this.closed = true;
      this.retry();
    };
  }

  private ping = () => {
    if (this.socket?.readyState !== WebSocket.OPEN) return;
    this.socket.send("ping");
    this.expectReply();
  };

  private expectReply() {
    clearTimeout(this.pongTimer);
    this.pongTimer = window.setTimeout(() => this.retry(), PONG_WITHIN);
  }

  private retry() {
    this.drop();
    if (this.closed) return;
    this.onState("reconnecting");
    clearTimeout(this.retryTimer);
    this.retryTimer = window.setTimeout(() => this.open(), backoffDelay(this.attempt++));
  }

  private wake = () => {
    if (this.closed || document.visibilityState === "hidden") return;
    if (this.socket) {
      this.ping();
    } else {
      clearTimeout(this.retryTimer);
      this.open();
    }
  };

  private drop() {
    clearInterval(this.pingTimer);
    clearTimeout(this.pongTimer);
    if (!this.socket) return;
    this.socket.onopen = this.socket.onmessage = this.socket.onclose = null;
    this.socket.close();
    this.socket = undefined;
  }
}
