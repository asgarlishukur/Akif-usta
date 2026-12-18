export interface BudgetConfig {
  currency: string;
  month_auto: number;      // automatic spending allowed up to this monthly total (AZN)
  month_hard: number;      // never exceeded, not even with manual approval
  month_variable: number;  // monthly variable (non-fixed) spend
  week_variable: number;
  piece_variable: number;  // default planned variable budget per production (80 s piece)
  step_ratio: number;      // step auto limit = planned * step_ratio
  credits_month: number;   // Flow credits per month (hard unless user buys credits)
  credit_ratio: number;
}

export function loadBudget(json: string | undefined): BudgetConfig {
  if (!json) throw new Error("BUDGET_JSON missing");
  const c = JSON.parse(json) as BudgetConfig;
  for (const k of ["month_auto", "month_hard", "month_variable", "week_variable", "piece_variable", "step_ratio", "credits_month", "credit_ratio"] as const) {
    if (typeof c[k] !== "number" || !(c[k] >= 0)) throw new Error(`budget config: bad ${k}`);
  }
  if (c.month_auto > c.month_hard) throw new Error("budget config: month_auto > month_hard");
  return c;
}
