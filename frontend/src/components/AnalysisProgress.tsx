"use client";

interface ProgressBarProps {
  progress: number;
  status: string;
  currentStep: string | null;
}

const statusLabels: Record<string, string> = {
  pending: "Pending",
  cloning: "Cloning Repository",
  scanning: "Scanning Files",
  static_analysis: "Running Static Analysis",
  running_agents: "Running AI Agents",
  aggregating: "Generating Report",
  completed: "Completed",
  failed: "Failed",
};

export function AnalysisProgress({ progress, status, currentStep }: ProgressBarProps) {
  return (
    <div className="card">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="font-semibold text-slate-900 dark:text-white">
          {statusLabels[status] || status}
        </h3>
        <span className="text-sm font-medium text-brand-600">{progress}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
        <div
          className="h-full rounded-full bg-brand-600 transition-all duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>
      {currentStep && (
        <p className="mt-2 text-sm text-slate-500">{currentStep}</p>
      )}
    </div>
  );
}
