/**
 * The robot test shown on the landing page. Fill this in from real eval runs
 * (platform > Eval runs). While it is null, the page says the test is still ahead.
 */
export interface PublicReceipt { raw: number; refined: number; random: number; trials: number; policy: string; task: string }

export const RECEIPT: PublicReceipt | null = null;
