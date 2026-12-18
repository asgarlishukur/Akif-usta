import { env } from "cloudflare:test";
import { loadBudget } from "../src/config";
export const db = () => env.DB;
export const cfg = () => loadBudget(env.BUDGET_JSON);
export const MONTH = "2026-12";
export async function planStep(step: string, unit: "AZN" | "CREDIT", planned: number, ratio = 1.3) {
  await env.DB.prepare("INSERT INTO budgets (unit, scope_type, scope_id, planned, ratio) VALUES (?, 'step', ?, ?, ?)").bind(unit, step, planned, ratio).run();
}
