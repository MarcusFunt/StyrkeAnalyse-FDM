import { useEffect, useState } from "react";
import { fetchJson } from "./runnerClient";

type State = "checking" | "ready" | "offline";
type Operation = "flexural" | "tensile" | "campaign" | "fdm-l2-isotropic" | "flexure-toolpath-elastic";
type Capability = { ready: boolean; detail: string };
const operations: Array<[Operation, string]> = [
  ["flexural", "Three-point bending"], ["tensile", "Tensile baseline"],
  ["campaign", "Tensile campaign reduction"], ["fdm-l2-isotropic", "Isotropic tensile FEM"],
  ["flexure-toolpath-elastic", "Toolpath bending FEM"],
];

export function useRunnerReadiness() {
  const [app, setApp] = useState<State>("checking");
  const [runner, setRunner] = useState<State>("checking");
  const [active, setActive] = useState<Partial<Record<Operation, Capability>>>({});
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    let activeEffect = true;
    let controller: AbortController | undefined;
    async function check() {
      controller?.abort();
      controller = new AbortController();
      const { signal } = controller;
      const [gui, scientific] = await Promise.allSettled([
        fetchJson("/api/health", "GUI server unavailable.", { signal }).then(() => { if (!signal.aborted) setApp("ready"); }),
        fetchJson<{ operations: Partial<Record<Operation, Capability>> }>("/api/runner-status", "Runner unavailable.", { signal }),
      ]);
      if (!activeEffect || signal.aborted) return;
      setApp(gui.status === "fulfilled" ? "ready" : "offline");
      setRunner(scientific.status === "fulfilled" ? "ready" : "offline");
      setActive(scientific.status === "fulfilled" ? scientific.value.operations : {});
    }
    void check();
    const timer = window.setInterval(() => void check(), 20_000);
    return () => { activeEffect = false; controller?.abort(); window.clearInterval(timer); };
  }, [refresh]);

  return {
    app, runner,
    status: (name: Operation): State => runner === "checking" ? "checking" : active[name]?.ready ? "ready" : "offline",
    detail: (name: Operation) => runner === "checking" ? "Checking scientific runner availability…" :
      active[name]?.detail ?? "The scientific runner is unavailable. Start the runner, then check services again.",
    operations: operations.map(([name, label]) => ({ name, label, capability: active[name] })),
    refresh: () => setRefresh((value) => value + 1),
  };
}
