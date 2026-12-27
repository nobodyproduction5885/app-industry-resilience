import { afterEach, describe, expect, it, vi } from "vitest";
import {
  nativeDesktopAvailable,
  openNativeCsv,
  saveNativeArtifact,
} from "./native";

type NativeGlobal = typeof globalThis & {
  __TAURI__?: {
    core?: {
      invoke?: (command: string, args?: Record<string, unknown>) => Promise<unknown>;
    };
  };
};

const target = globalThis as NativeGlobal;

afterEach(() => {
  delete target.__TAURI__;
});

describe("native desktop bridge", () => {
  it("stays unavailable in the browser-local workstation", async () => {
    expect(nativeDesktopAvailable()).toBe(false);
    expect(await openNativeCsv()).toBeNull();
    expect(
      await saveNativeArtifact({
        fileName: "sample.json",
        blob: new Blob(["{}"], { type: "application/json" }),
      }),
    ).toBe("unavailable");
  });

  it("returns selected CSV bytes without requiring a filesystem path", async () => {
    const invoke = vi.fn(async (command: string) => {
      expect(command).toBe("native_open_csv");
      return {
        name: "user-upload.csv",
        contentBase64: btoa("industry_code,year\n311,2021\n"),
      };
    });
    target.__TAURI__ = { core: { invoke } };

    const file = await openNativeCsv();
    expect(file?.name).toBe("user-upload.csv");
    expect(new TextDecoder().decode(await file?.arrayBuffer())).toContain("311,2021");
    expect(invoke).toHaveBeenCalledTimes(1);
  });

  it("sends export bytes to the native Save As command", async () => {
    const invoke = vi.fn(async (command: string, args?: Record<string, unknown>) => {
      expect(command).toBe("native_save_artifact");
      expect(args).toEqual({
        request: {
          suggestedName: "industry.json",
          contentBase64: btoa('{"ok":true}'),
        },
      });
      return { saved: true };
    });
    target.__TAURI__ = { core: { invoke } };

    expect(
      await saveNativeArtifact({
        fileName: "industry.json",
        blob: new Blob(['{"ok":true}'], { type: "application/json" }),
      }),
    ).toBe("saved");
  });

  it("treats a cancelled Save As dialog as handled", async () => {
    target.__TAURI__ = {
      core: {
        invoke: vi.fn(async () => ({ saved: false })),
      },
    };
    expect(
      await saveNativeArtifact({
        fileName: "industry.csv",
        blob: new Blob(["a,b\n1,2\n"], { type: "text/csv" }),
      }),
    ).toBe("cancelled");
  });
});
