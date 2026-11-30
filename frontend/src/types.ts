export type Job = {
  id: number;
  code: string;
  customer: string;
  vehicle: string;
  repair: string;
  parts: number;
  labour: number;
  total: number;
  paid: number;
  balance: number;
  delivery: string;
  status: string;
  created: string;
  demo: boolean;
};
export type Item = {
  id: number;
  name: string;
  quantity: number;
  minimum: number;
};
export type Payment = {
  id: number;
  job_id: number;
  customer: string;
  vehicle: string;
  amount: number;
  method: string;
  at: string;
  demo: boolean;
};
export type Activity = {
  id: number;
  title: string;
  detail: string;
  kind: string;
  at: string;
  undone: boolean;
};
export type Workshop = {
  workshop: string;
  today: string;
  jobs: Job[];
  payments: Payment[];
  items: Item[];
  activity: Activity[];
  movements: { id: number; item: string; delta: number; at: string }[];
  metrics: {
    todayJobs: number;
    awaiting: number;
    collections: number;
    outstanding: number;
    lowStock: number;
  };
};
export type Card = Record<string, unknown>;
export type Pending = {
  token: string;
  kind: string;
  data: Card;
  missing: string[];
};
export type Pair = { user: string; assistant: string };
export type Reply = {
  message: string;
  intent: string;
  saved: boolean;
  pending: Pending | null;
  card: Card | null;
};
export type Locale = "en-IN" | "hi-IN" | "mr-IN";
export const money = (v: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: v % 100 ? 2 : 0,
  }).format(v / 100);
export const dayLabel = (d: string) =>
  new Date(d.slice(0, 10) + "T12:00:00+05:30").toLocaleDateString("en-IN", {
    month: "short",
    day: "numeric",
    timeZone: "Asia/Kolkata",
  });
export function apiUrl(path: string) {
  const origin = (import.meta.env.VITE_BACKEND_ORIGIN || "").replace(/\/+$/, "");
  return origin + "/api/" + path;
}

export async function api<T>(
  url: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const r = await fetch(apiUrl(url), {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!r.ok) throw new Error("Workshop request failed (" + r.status + ").");
  return r.json();
}
