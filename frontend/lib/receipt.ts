/**
 * The result shown on the landing page. Fill this in from a real eval run
 * (platform > Eval runs). While it is null, the page says results are pending.
 */
export interface PublicReceipt { raw: number; refined: number; trials: number; policy: string; task: string }

export const RECEIPT: PublicReceipt | null = null;
