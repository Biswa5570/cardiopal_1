"use client";

import React, { useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ZoomIn, ZoomOut, RotateCcw } from "lucide-react";
import { WaveformData } from "@/types";
import { Button, ProvenanceBadge } from "@/components/ui/primitives";

interface EcgWaveformChartProps {
  waveform: WaveformData;
  signalQuality: string;
  availablePresets?: { id: string; label: string }[];
  selectedPreset?: string;
  onPresetChange?: (preset: string) => void;
}

export function EcgWaveformChart({
  waveform,
  signalQuality,
  availablePresets,
  selectedPreset,
  onPresetChange,
}: EcgWaveformChartProps) {
  const [zoomWindow, setZoomWindow] = useState<[number, number]>([0, 100]);

  const points = useMemo(() => {
    const total = waveform.samples?.length || 0;
    if (total === 0) return [];
    const startIdx = Math.floor((zoomWindow[0] / 100) * total);
    const endIdx = Math.max(startIdx + 50, Math.floor((zoomWindow[1] / 100) * total));
    const slice = [];
    for (let i = startIdx; i < Math.min(endIdx, total); i++) {
      slice.push({
        timeSec: Number(((waveform.timestamps_ms[i] || 0) / 1000).toFixed(3)),
        mv: waveform.samples[i],
      });
    }
    return slice;
  }, [waveform, zoomWindow]);

  const handleZoomIn = () => {
    setZoomWindow(([s, e]) => {
      const span = e - s;
      if (span <= 25) return [s, e];
      const delta = span * 0.2;
      return [Math.round(s + delta), Math.round(e - delta)];
    });
  };

  const handleZoomOut = () => {
    setZoomWindow(([s, e]) => [Math.max(0, s - 15), Math.min(100, e + 15)]);
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-clinical-navy">{waveform.lead_name}</span>
          <ProvenanceBadge kind="simulated" />
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
            {waveform.sampling_rate_hz} Hz • Signal: {signalQuality.replace(/_/g, " ")}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {availablePresets && onPresetChange && (
            <select
              aria-label="Waveform Preset"
              value={selectedPreset || waveform.preset}
              onChange={(e) => onPresetChange(e.target.value)}
              className="h-8 rounded-lg border border-slate-200 bg-white px-2 text-xs text-slate-700"
            >
              {availablePresets.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          )}
          <Button size="sm" variant="outline" onClick={handleZoomIn} title="Zoom in">
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button size="sm" variant="outline" onClick={handleZoomOut} title="Zoom out">
            <ZoomOut className="h-3.5 w-3.5" />
          </Button>
          <Button size="sm" variant="outline" onClick={() => setZoomWindow([0, 100])} title="Reset zoom">
            <RotateCcw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      <div className="h-64 w-full rounded-lg border border-slate-200 bg-[#FAFDFD] p-2">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
            <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" />
            <XAxis
              dataKey="timeSec"
              tick={{ fontSize: 11, fill: "#64748B" }}
              tickFormatter={(v) => `${v}s`}
              minTickGap={25}
            />
            <YAxis
              domain={[-1.0, 1.6]}
              tick={{ fontSize: 11, fill: "#64748B" }}
              tickFormatter={(v) => `${v} mV`}
            />
            <Tooltip
              formatter={(value: number) => [`${value} mV`, "Synthetic Amplitude"]}
              labelFormatter={(label) => `Time: ${label}s`}
            />
            <ReferenceLine y={0} stroke="#CBD5E1" />
            <Line
              type="monotone"
              dataKey="mv"
              stroke="#0D9488"
              strokeWidth={1.8}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
        <span>{waveform.disclaimer}</span>
        {waveform.annotations?.length > 0 && (
          <span>Markers: {waveform.annotations.slice(0, 3).map((a) => `${a.label} @ ${a.time_ms}ms`).join(" • ")}</span>
        )}
      </div>
    </div>
  );
}
