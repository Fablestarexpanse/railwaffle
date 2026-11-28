import { invoke, isTauri } from "@tauri-apps/api/core";

export class RpcError extends Error {
  constructor(public readonly code: string, message: string) {
    super(message);
    this.name = "RpcError";
  }
}

type Reply<T> = { id: string } & (
  | { ok: true; result: T }
  | { ok: false; error: { code: string; message: string } }
);

const httpUrl = import.meta.env.VITE_RW_HTTP ?? "http://127.0.0.1:8765/rpc";
let sequence = 0;

async function browserReply(request: string): Promise<string> {
  const response = await fetch(httpUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: request,
  });
  return response.text();
}

export async function rpc<T>(method: string, params: object = {}): Promise<T> {
  const id = String(++sequence);
  const request = JSON.stringify({ id, method, params });
  let raw: string;
  try {
    raw = isTauri()
      ? await invoke<string>("rpc_call", { request })
      : await browserReply(request);
  } catch (error) {
    throw new RpcError("transport", error instanceof Error ? error.message : String(error));
  }
  let reply: Reply<T>;
  try {
    reply = JSON.parse(raw) as Reply<T>;
  } catch {
    throw new RpcError("protocol", "The core returned invalid JSON");
  }
  if (reply?.id !== id || typeof reply.ok !== "boolean") {
    throw new RpcError("protocol", "The core returned an invalid or mismatched reply");
  }
  if (reply.ok && "result" in reply) return reply.result;
  if (!reply.ok && typeof reply.error?.code === "string" && typeof reply.error.message === "string") {
    throw new RpcError(reply.error.code, reply.error.message);
  }
  throw new RpcError("protocol", "The core reply is missing its result or error");
}
