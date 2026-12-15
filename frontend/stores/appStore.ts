import { create } from "zustand";
import { DemoRoleKey } from "@/types";

interface AppStore {
  demoUserKey: DemoRoleKey;
  selectedEventId: string | null;
  selectedPatientId: string | null;
  wsConnected: boolean;
  globalSearch: string;
  compactDensity: boolean;
  setDemoUserKey: (key: DemoRoleKey) => void;
  setSelectedEventId: (id: string | null) => void;
  setSelectedPatientId: (id: string | null) => void;
  setWsConnected: (connected: boolean) => void;
  setGlobalSearch: (q: string) => void;
  setCompactDensity: (compact: boolean) => void;
}

export const useAppStore = create<AppStore>((set) => ({
  demoUserKey: "clinician",
  selectedEventId: null,
  selectedPatientId: "PAT-1001",
  wsConnected: false,
  globalSearch: "",
  compactDensity: false,
  setDemoUserKey: (demoUserKey) => set({ demoUserKey }),
  setSelectedEventId: (selectedEventId) => set({ selectedEventId }),
  setSelectedPatientId: (selectedPatientId) => set({ selectedPatientId }),
  setWsConnected: (wsConnected) => set({ wsConnected }),
  setGlobalSearch: (globalSearch) => set({ globalSearch }),
  setCompactDensity: (compactDensity) => set({ compactDensity }),
}));
