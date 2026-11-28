import { useEffect, useState } from "react";
import { rpc } from "./rpc";
import type { PrinterRef, TrackResult } from "./types";

export type GenerationState = { result: TrackResult | null; busy: boolean; error: string | null };
const waiting: GenerationState = { result: null, busy: false, error: null };

export function useGenerate(params: Record<string, unknown>, printer: PrinterRef | null, overrides: object[], enabled: boolean, retry: number) {
  const [settled, setSettled] = useState<{ key: string; state: GenerationState } | null>(null);
  const request = JSON.stringify({ params, printer, overrides });
  const key = `${retry}:${request}`;
  useEffect(() => {
    if (!enabled) return;
    let current = true;
    const timer = setTimeout(async () => {
      try {
        const result = await rpc<TrackResult>("track.generate", JSON.parse(request));
        if (current) setSettled({ key, state: { result, busy: false, error: null } });
      } catch (error) {
        if (current) setSettled({ key, state: { ...waiting, error: error instanceof Error ? error.message : String(error) } });
      }
    }, 250);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [enabled, key, request]);
  if (!enabled) return waiting;
  if (settled?.key === key) return settled.state;
  return { result: settled?.state.result ?? null, busy: true, error: null };
}
