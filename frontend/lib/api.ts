"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type Label = "reach" | "grasp" | "move" | "place" | "release";
export const LABELS: Label[] = ["reach", "grasp", "move", "place", "release"];
export type Status = "new" | "kept" | "rejected";

export interface Segment { id?: number; t_start: number; t_end: number; label: Label; text: string; origin?: "auto" | "manual" }
export interface Dataset {
  id: number; name: string; version: number; kind: "raw" | "curated"; parent_id: number | null;
  source: "teleop" | "egocentric"; task: string; root: string; fps: number; robot_type: string | null; created_at: string;
  contributor_id: number | null; protocol_version: string; hardware: string; cost_eur: number | null; in_metrics: boolean;
  customer: string; reuse: "none" | "results" | "data"; converted_from: string; removed: Removed | null;
}
/** What a curated version left out. */
export interface Removed { episodes: number; of: number; flags: Record<string, number>; unflagged: number; checks: Record<string, string[]> }
export interface Share { part: number; whole: number; share: number; low: number; high: number }
export interface Contributor {
  id: number; code: string; consent_version: string; consent_date: string | null; hourly_rate_eur: number | null;
  revenue_share_pct: number | null; datasets: number; usable_hours: number; qa_pass: Share | null;
}
export interface Metrics {
  datasets: number; left_out: number; cost_per_hour: number | null; cost_eur: number | null; costed: number; qa_pass: Share | null;
  no_person: Share | null; usable_hours: number; weeks: { week: string; hours: number }[]; label_accuracy: Share | null;
  receipts: (Comparison & { name: string })[];
}
export interface NextLabel { accuracy: Share | null; segment: Segment & { id: number } | null; episode?: Episode; cameras?: string[] }
export interface DatasetSummary extends Dataset {
  episodes: number; duration_s: number; frames: number; status: Record<Status, number>;
  kept_s: number; checked: number; flagged: number; labelled: number; flags: Record<string, number>;
  pushes: boolean; // object and hand were followed, so a push policy can be trained
}
export interface Step { name: string; title: string; stage: "qa" | "segment"; done: boolean }
export interface DatasetDetail extends DatasetSummary {
  parent: DatasetSummary | null; cameras: string[]; modules: Step[];
  versions: { id: number; version: number; kind: string }[]; train_runs: number; evals: number;
}
export interface Episode {
  id: number; dataset_id: number; index: number; source: string; fps: number; n_frames: number; duration_s: number;
  task: string; consent: boolean; checksum: string; status: Status; parent_episode_id: number | null;
  operator: string; session: string;
}
export interface EpisodeRow extends Episode { score: number | null; flags: string[]; flag_text: Record<string, string>; segments: Segment[]; dataset?: DatasetRef }
export interface Check { name: string; score: number | null; ok: boolean }
export interface QA { module: string; score: number; flags: string[]; details: { checks?: Check[] } & Record<string, unknown> }
export interface Signals { t: number[]; names: string[]; state: number[][] | null; action: number[][] | null }
export interface EpisodeDetail extends Episode {
  dataset: Dataset; cameras: string[]; segments: Segment[]; qa: QA[]; signals: Signals | null;
  prev_id: number | null; next_id: number | null;
}
export interface Job {
  id: number; kind: string; status: "queued" | "running" | "done" | "failed"; progress: number; total: number;
  message: string; error: string; result: Record<string, number>;
}
export interface DatasetRef { id: number; name: string; version: number; kind: string }
export interface TrainRun {
  id: number; dataset_id: number; dataset: DatasetRef; policy: string; steps: number; batch_size: number; seed: number;
  device: string; status: "running" | "done" | "failed" | "stopped" | "interrupted"; error: string; created_at: string;
  step: number; loss: number | null;
}
export interface TrainRunDetail extends TrainRun {
  curve: { step: number; loss: number }[]; log: string[]; checkpoint: string | null; rollout_command: string | null;
  virtual_test: VirtualTest | null;
}
export type Point = [number, number];
/** Where object and hand were in one video, in centimetres on the table. */
export interface PushTrack {
  episode: number; fps: number; object: (Point | null)[]; push: (Point | null)[]; note: Point; radius: number;
  start_cm: number; end_cm: number; object_found: number; push_found: number;
}
export interface PushData { cards: Point[][]; area: [Point, Point]; tracks: PushTrack[] }
export interface VirtualTest {
  trials: number; on_note: number; untrained_on_note: number; median_cm: number; note: Point; radius: number; cards: Point[][];
  paths: { on_note: boolean; points: Point[] }[];
}
export interface Result { policy: string; train_steps: number; trials: number; successes: number; rate: number; low: number; high: number }
export interface Comparison {
  raw_version: number; curated_version: number; raw: Result; curated: Result; diff: number; low: number; high: number; p: number;
  same_setup: boolean | null;
}
export interface Receipt {
  name: string; versions: { dataset_id: number; version: number; kind: string; removed: Removed | null; results: Result[] }[]; comparisons: Comparison[];
}
export interface ModuleInfo { name: string; title: string; stage: string; sources: string[]; description: string }
export interface Bench { ports: string[]; arms: number; connected: boolean }
export interface EvalRun {
  id: number; dataset_id: number; dataset: { name: string; version: number; kind: string }; policy: string;
  train_steps: number; trials: number; successes: number; notes: string; date: string; each: TrialIn[];
}
export interface TrialIn { start: string; success: boolean; failure: "" | "missed_grasp" | "dropped" | "missed_target" | "other"; notes?: string }

export interface AuthState { enabled: boolean; email: string | null }
export interface SampleRequest { id: number; name: string; email: string; lab: string; message: string; created_at: string }

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: body && !form ? { "Content-Type": "application/json" } : undefined,
      body: form ? body : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the app server.");
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error("The backend isn't responding. Is it running on port 8000?");
  }
  if (res.status === 401 && path !== "/auth" && !location.pathname.startsWith("/signin")) {
    location.assign(`/signin?next=${encodeURIComponent(location.pathname + location.search)}`);
  }
  if (!res.ok) {
    const detail = (data as { detail?: unknown }).detail;
    // FastAPI reports validation problems as a list.
    throw new Error(
      Array.isArray(detail) ? detail.map((d: { msg: string }) => d.msg.replace("Value error, ", "")).join("; ") : String(detail ?? res.status),
    );
  }
  return data as T;
}

/** Loads a path, and reloads it every `pollMs` while that is set. */
export function useApi<T>(path: string | null, pollMs?: number | ((data: T | null) => number | undefined)) {
  const [state, setState] = useState<{ path: string | null; data: T | null; error: string }>({ path: null, data: null, error: "" });
  const current = useRef(path);
  useEffect(() => {
    current.current = path;
  }, [path]);

  const reload = useCallback(async () => {
    if (!path) return;
    try {
      const data = await api<T>(path);
      if (current.current === path) setState({ path, data, error: "" });
    } catch (e) {
      if (current.current === path) setState((s) => ({ path, data: s.path === path ? s.data : null, error: (e as Error).message }));
    }
  }, [path]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const data = state.path === path ? state.data : null;
  const every = typeof pollMs === "function" ? pollMs(data) : pollMs;
  useEffect(() => {
    if (!every) return;
    const timer = setInterval(reload, every);
    return () => clearInterval(timer);
  }, [every, reload]);

  return { data, error: state.path === path ? state.error : "", reload };
}

/** Polls a job until it ends. Throws if it failed. */
export async function finishJob(job: Job, onProgress?: (job: Job) => void): Promise<Job> {
  let j = job;
  while (j.status === "queued" || j.status === "running") {
    onProgress?.(j);
    await new Promise((r) => setTimeout(r, 400));
    j = await api<Job>(`/jobs/${job.id}`);
  }
  if (j.status === "failed") throw new Error(j.error);
  return j;
}

export const human = (s: string) => s.replaceAll("_", " ");
export const pct = (x: number) => `${Math.round(x * 100)}%`;
export const minutes = (s: number) => (s < 90 ? `${s.toFixed(0)} s` : `${(s / 60).toFixed(1)} min`);
export const episodeName = (e: { index: number; source: string }) => `${e.source === "teleop" ? "ep" : "ego"}_${String(e.index).padStart(3, "0")}`;
export const cameraName = (key: string) => human(key.split(".").pop() ?? key);
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
