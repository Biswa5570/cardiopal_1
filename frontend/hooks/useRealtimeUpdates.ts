"use client";

import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { WS_BASE } from "@/services/api";
import { useAppStore } from "@/stores/appStore";

export function useRealtimeUpdates() {
  const queryClient = useQueryClient();
  const setWsConnected = useAppStore((s) => s.setWsConnected);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    let active = true;
    let eventsWs: WebSocket | null = null;
    let traceWs: WebSocket | null = null;

    const invalidateClinicalData = () => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["system-status"] });
      queryClient.invalidateQueries({ queryKey: ["agents-status"] });
      queryClient.invalidateQueries({ queryKey: ["agent-trace"] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["audit"] });
    };

    const startPollingFallback = () => {
      if (!pollTimer.current) {
        pollTimer.current = setInterval(() => {
          invalidateClinicalData();
        }, 8000);
      }
    };

    const stopPollingFallback = () => {
      if (pollTimer.current) {
        clearInterval(pollTimer.current);
        pollTimer.current = null;
      }
    };

    const connect = () => {
      if (!active) return;
      try {
        eventsWs = new WebSocket(`${WS_BASE}/ws/events`);
        traceWs = new WebSocket(`${WS_BASE}/ws/agent-trace`);

        eventsWs.onopen = () => {
          if (!active) return;
          setWsConnected(true);
          stopPollingFallback();
        };

        eventsWs.onmessage = () => {
          invalidateClinicalData();
        };

        traceWs.onmessage = () => {
          queryClient.invalidateQueries({ queryKey: ["agent-trace"] });
          queryClient.invalidateQueries({ queryKey: ["agents-status"] });
          queryClient.invalidateQueries({ queryKey: ["audit"] });
        };

        const scheduleReconnect = () => {
          if (!active) return;
          setWsConnected(false);
          startPollingFallback();
          if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
          reconnectTimer.current = setTimeout(connect, 4000);
        };

        eventsWs.onclose = scheduleReconnect;
        eventsWs.onerror = scheduleReconnect;
      } catch {
        setWsConnected(false);
        startPollingFallback();
      }
    };

    connect();

    return () => {
      active = false;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      if (pollTimer.current) clearInterval(pollTimer.current);
      eventsWs?.close();
      traceWs?.close();
    };
  }, [queryClient, setWsConnected]);
}
