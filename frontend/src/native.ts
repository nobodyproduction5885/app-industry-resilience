import type { DownloadArtifact, LocalCsvFile } from "./api";

type NativeInvoke = <T>(command: string, args?: Record<string, unknown>) => Promise<T>;

type NativeGlobal = typeof globalThis & {
  __TAURI__?: {
    core?: {
      invoke?: NativeInvoke;
    };
  };
};

type NativeCsvSelection = {
  name: string;
  contentBase64: string;
};

type NativeSaveResult = {
  saved: boolean;
};

export type NativeSaveOutcome = "unavailable" | "saved" | "cancelled";

function invokeFunction(): NativeInvoke | null {
  const candidate = (globalThis as NativeGlobal).__TAURI__?.core?.invoke;
  return typeof candidate === "function" ? candidate : null;
}

export function nativeDesktopAvailable(): boolean {
  return invokeFunction() !== null;
}

export async function openNativeCsv(): Promise<LocalCsvFile | null> {
  const invoke = invokeFunction();
  if (!invoke) return null;
  const selection = await invoke<NativeCsvSelection | null>("native_open_csv");
  if (!selection) return null;
  const bytes = decodeBase64(selection.contentBase64);
  const blob = new Blob([bytes], { type: "text/csv" });
  return {
    name: selection.name,
    arrayBuffer: () => blob.arrayBuffer(),
  };
}

export async function saveNativeArtifact(
  artifact: DownloadArtifact,
): Promise<NativeSaveOutcome> {
  const invoke = invokeFunction();
  if (!invoke) return "unavailable";
  const bytes = new Uint8Array(await artifact.blob.arrayBuffer());
  const result = await invoke<NativeSaveResult>("native_save_artifact", {
    request: {
      suggestedName: artifact.fileName,
      contentBase64: encodeBase64(bytes),
    },
  });
  return result.saved ? "saved" : "cancelled";
}

function encodeBase64(bytes: Uint8Array): string {
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + 0x8000));
  }
  return btoa(binary);
}

function decodeBase64(value: string): Uint8Array<ArrayBuffer> {
  const binary = atob(value);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}
