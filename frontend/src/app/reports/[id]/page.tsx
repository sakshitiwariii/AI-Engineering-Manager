"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { DashboardLayout } from "@/components/DashboardLayout";
import { ScoreRing } from "@/components/ScoreRing";
import { ScoreBarChart, ScoreRadarChart, SeverityPieChart } from "@/components/Charts";
import { api, ReportDetail } from "@/lib/api";
import { getSeverityColor } from "@/lib/utils";
import {
  ArrowLeft,
  Download,
  Trash2,
  Cpu,
  Layers,
  ShieldAlert,
  Zap,
  CheckCircle2,
  FileCode2,
  Terminal,
  FileText,
  Sparkles,
  Server,
  FolderTree,
  Lightbulb,
  Save,
  Check,
} from "lucide-react";

interface PriorityFix {
  title: string;
  severity: string;
  category: string;
  description: string;
  recommendation: string;
}

interface FutureImprovement {
  title: string;
  category: string;
  description: string;
  impact: string;
}

interface ProjectAnalyzerData {
  summary?: string;
  project_type?: string;
  frameworks?: string[];
  languages?: Record<string, number>;
  database?: string;
  deployment?: string[];
  folder_structure_assessment?: string;
}

export default function ReportDetailPage() {
  const params = useParams();
  const reportId = params.id as string;
  const [report, setReport] = useState<ReportDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedDomain, setSelectedDomain] = useState<string>("architecture");
  const [customNotes, setCustomNotes] = useState<string>("");
  const [savedNotes, setSavedNotes] = useState(false);

  useEffect(() => {
    api.getReport(reportId).then((r) => {
      setReport(r);
      if (typeof window !== "undefined") {
        const stored = localStorage.getItem(`report_notes_${reportId}`);
        if (stored) setCustomNotes(stored);
      }
    }).finally(() => setLoading(false));
  }, [reportId]);

  const handleSaveNotes = () => {
    if (typeof window !== "undefined") {
      localStorage.setItem(`report_notes_${reportId}`, customNotes);
      setSavedNotes(true);
      setTimeout(() => setSavedNotes(false), 2500);
    }
  };

  const handleDelete = async () => {
    if (!confirm("Delete this report?")) return;
    await api.deleteReport(reportId);
    window.location.href = "/reports";
  };

  const downloadPdf = async () => {
    const response = await fetch(api.getReportPdfUrl(reportId), {
      headers: { Authorization: `Bearer ${api.getToken()}` },
    });
    if (!response.ok) throw new Error("Failed to download PDF");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `engineering-report-${reportId}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadJson = async () => {
    const data = await fetch(api.getReportJsonUrl(reportId), {
      headers: { Authorization: `Bearer ${api.getToken()}` },
    }).then((r) => r.json());
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `report-${reportId}.json`;
    a.click();
  };

  if (loading) {
    return (
      <DashboardLayout>
        <div className="flex h-64 items-center justify-center">
          <div className="text-center">
            <div className="mx-auto mb-3 h-8 w-8 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
            <p className="text-sm text-slate-500">Loading analysis report...</p>
          </div>
        </div>
      </DashboardLayout>
    );
  }

  if (!report) {
    return (
      <DashboardLayout>
        <p className="text-red-500">Report not found</p>
      </DashboardLayout>
    );
  }

  const data = report.report_data as Record<string, any>;
  const scores = (data.scores as Record<string, number>) || {};
  const priorityFixes = (data.priority_fixes as PriorityFix[]) || [];
  const improvements = (data.future_improvements as FutureImprovement[]) || [];
  const agentOutputs = (data.agent_outputs as Record<string, any>) || {};
  const projectAnalyzer = (agentOutputs.project_analyzer as ProjectAnalyzerData) || {};
  const staticSummary = (data.static_analysis_summary as Record<string, any>) || {};

  const severityData = priorityFixes.reduce(
    (acc, fix) => {
      const sev = (fix.severity || "medium").toLowerCase();
      const existing = acc.find((a) => a.name === sev);
      if (existing) existing.value += 1;
      else acc.push({ name: sev, value: 1 });
      return acc;
    },
    [] as { name: string; value: number }[]
  );

  // Domain recommendation catalog
  const domainTabs = [
    { id: "architecture", label: "Architecture", icon: Layers, data: agentOutputs.architecture },
    { id: "performance", label: "Performance", icon: Zap, data: agentOutputs.performance },
    { id: "security", label: "Security", icon: ShieldAlert, data: agentOutputs.security },
    { id: "quality", label: "Code Quality", icon: FileCode2, data: agentOutputs.code_quality },
    { id: "testing", label: "Testing & QA", icon: CheckCircle2, data: agentOutputs.testing },
    { id: "devops", label: "DevOps & CI/CD", icon: Terminal, data: agentOutputs.devops },
    { id: "documentation", label: "Documentation", icon: FileText, data: agentOutputs.documentation },
  ];

  const activeDomainInfo = domainTabs.find((t) => t.id === selectedDomain) || domainTabs[0];

  return (
    <DashboardLayout>
      <Link
        href="/reports"
        className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 transition hover:text-brand-600 dark:text-slate-400 dark:hover:text-brand-400"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Reports
      </Link>

      {/* Header */}
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{report.title}</h1>
            <span className="rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-600 dark:bg-brand-900/30 dark:text-brand-400">
              {projectAnalyzer.project_type || "Engineering Analysis"}
            </span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Generated {new Date(report.created_at).toLocaleString()} • ID: {reportId.slice(0, 8)}...
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={downloadPdf} className="btn-secondary text-xs sm:text-sm">
            <Download className="mr-1.5 h-4 w-4" /> Export PDF
          </button>
          <button onClick={downloadJson} className="btn-secondary text-xs sm:text-sm">
            <Download className="mr-1.5 h-4 w-4" /> JSON
          </button>
          <button onClick={handleDelete} className="btn-secondary text-xs text-red-600 hover:bg-red-50 dark:hover:bg-red-900/30 sm:text-sm">
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* 1. Project Profile & Description Card */}
      <div className="mb-8 overflow-hidden rounded-xl border border-slate-200 bg-gradient-to-br from-slate-50 to-white p-6 shadow-sm dark:border-slate-800 dark:from-slate-900 dark:to-slate-800/60">
        <div className="mb-4 flex items-center gap-2 text-brand-600 dark:text-brand-400">
          <Cpu className="h-5 w-5" />
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">Project Overview & Architecture Profile</h2>
        </div>

        <p className="mb-6 leading-relaxed text-slate-700 dark:text-slate-300">
          {projectAnalyzer.summary || data.executive_summary || report.summary}
        </p>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* Tech Stack */}
          <div className="rounded-lg border border-slate-200/80 bg-white p-3.5 shadow-sm dark:border-slate-700/80 dark:bg-slate-800/80">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase text-slate-400">
              <Layers className="h-3.5 w-3.5 text-brand-500" /> Core Frameworks
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {projectAnalyzer.frameworks && projectAnalyzer.frameworks.length > 0 ? (
                projectAnalyzer.frameworks.map((fw, idx) => (
                  <span key={idx} className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-700 dark:text-slate-200">
                    {fw}
                  </span>
                ))
              ) : (
                <span className="text-xs text-slate-400">Standard Library</span>
              )}
            </div>
          </div>

          {/* Database & Storage */}
          <div className="rounded-lg border border-slate-200/80 bg-white p-3.5 shadow-sm dark:border-slate-700/80 dark:bg-slate-800/80">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase text-slate-400">
              <Server className="h-3.5 w-3.5 text-amber-500" /> Database / Storage
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-900 dark:text-white">
              {projectAnalyzer.database || "Standard / File Storage"}
            </p>
          </div>

          {/* Deployment & DevOps */}
          <div className="rounded-lg border border-slate-200/80 bg-white p-3.5 shadow-sm dark:border-slate-700/80 dark:bg-slate-800/80">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase text-slate-400">
              <Terminal className="h-3.5 w-3.5 text-emerald-500" /> Deployment Ready
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {projectAnalyzer.deployment && projectAnalyzer.deployment.length > 0 ? (
                projectAnalyzer.deployment.map((dep, idx) => (
                  <span key={idx} className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">
                    {dep}
                  </span>
                ))
              ) : (
                <span className="text-xs text-slate-400">Standard Environment</span>
              )}
            </div>
          </div>

          {/* File Count & Metrics */}
          <div className="rounded-lg border border-slate-200/80 bg-white p-3.5 shadow-sm dark:border-slate-700/80 dark:bg-slate-800/80">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase text-slate-400">
              <FolderTree className="h-3.5 w-3.5 text-blue-500" /> Codebase Scope
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-900 dark:text-white">
              {staticSummary.total_files || "N/A"} files scanned
            </p>
          </div>
        </div>

        {/* Languages Distribution */}
        {projectAnalyzer.languages && Object.keys(projectAnalyzer.languages).length > 0 && (
          <div className="mt-5 border-t border-slate-200/60 pt-4 dark:border-slate-700/60">
            <p className="mb-2 text-xs font-semibold uppercase text-slate-400">Languages Breakdown</p>
            <div className="flex flex-wrap gap-3">
              {Object.entries(projectAnalyzer.languages).map(([lang, pct]) => (
                <div key={lang} className="flex items-center gap-2 text-xs">
                  <span className="font-semibold text-slate-800 dark:text-slate-200">{lang}:</span>
                  <div className="h-2 w-20 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                    <div className="h-full bg-brand-500" style={{ width: `${Math.min(pct, 100)}%` }} />
                  </div>
                  <span className="text-slate-500 dark:text-slate-400">{pct}%</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Folder Structure Assessment */}
        {projectAnalyzer.folder_structure_assessment && (
          <div className="mt-4 rounded-lg bg-slate-100/80 p-3 text-xs leading-relaxed text-slate-600 dark:bg-slate-800/50 dark:text-slate-300">
            <span className="font-semibold text-slate-900 dark:text-white">Directory Organization Assessment: </span>
            {projectAnalyzer.folder_structure_assessment}
          </div>
        )}
      </div>

      {/* 2. Overall Score & Executive Summary */}
      <div className="mb-8 grid gap-6 lg:grid-cols-3">
        <div className="card flex flex-col items-center justify-center lg:col-span-1">
          <ScoreRing score={report.overall_score} label="Overall Engineering Score" />
          <p className="mt-4 text-center text-xs text-slate-500">
            Weighted assessment across Architecture, Security, Quality, Performance, Testing, DevOps & Docs.
          </p>
        </div>
        <div className="card lg:col-span-2">
          <div className="mb-3 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-500" />
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Executive Summary</h2>
          </div>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            {(data.executive_summary as string) || report.summary}
          </p>
        </div>
      </div>

      {/* 3. Charts Breakdown */}
      <div className="mb-8 grid gap-6 lg:grid-cols-2">
        <div className="card">
          <h2 className="mb-4 text-lg font-semibold">Category Score Breakdown</h2>
          <ScoreBarChart scores={scores} />
        </div>
        <div className="card">
          <h2 className="mb-4 text-lg font-semibold">Engineering Radar</h2>
          <ScoreRadarChart scores={scores} />
        </div>
      </div>

      {/* 4. Domain-by-Domain Improvement Suggestions */}
      <div className="card mb-8">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Lightbulb className="h-5 w-5 text-amber-500" />
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">Domain Improvement Suggestions</h2>
          </div>
          <span className="text-xs text-slate-400">Click a category to view specialized recommendations</span>
        </div>

        {/* Domain Navigation Tabs */}
        <div className="mb-6 flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-700">
          {domainTabs.map((tab) => {
            const Icon = tab.icon;
            const isSelected = selectedDomain === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setSelectedDomain(tab.id)}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  isSelected
                    ? "bg-brand-600 text-white shadow-sm"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* Selected Domain Content */}
        <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-5 dark:border-slate-700/80 dark:bg-slate-850/50">
          <h3 className="mb-3 font-semibold text-slate-900 dark:text-white">
            Recommended Improvements for {activeDomainInfo.label}:
          </h3>

          {activeDomainInfo.data?.recommendations && activeDomainInfo.data.recommendations.length > 0 ? (
            <ul className="space-y-2.5">
              {activeDomainInfo.data.recommendations.map((rec: string, idx: number) => (
                <li key={idx} className="flex items-start gap-2.5 text-sm text-slate-700 dark:text-slate-300">
                  <span className="mt-1 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-brand-100 text-[10px] font-bold text-brand-700 dark:bg-brand-900 dark:text-brand-300">
                    {idx + 1}
                  </span>
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">No specific warnings detected for this category. Good work!</p>
          )}

          {activeDomainInfo.data?.strengths && (
            <div className="mt-4 border-t border-slate-200 pt-3 dark:border-slate-700">
              <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">Detected Strengths:</span>
              <ul className="mt-1.5 list-inside list-disc space-y-1 text-xs text-slate-600 dark:text-slate-400">
                {activeDomainInfo.data.strengths.map((st: string, idx: number) => (
                  <li key={idx}>{st}</li>
                ))}
              </ul>
            </div>
          )}

          {activeDomainInfo.data?.missing_sections && (
            <div className="mt-4 border-t border-slate-200 pt-3 dark:border-slate-700">
              <span className="text-xs font-semibold text-amber-600 dark:text-amber-400">Missing Elements:</span>
              <ul className="mt-1.5 list-inside list-disc space-y-1 text-xs text-slate-600 dark:text-slate-400">
                {activeDomainInfo.data.missing_sections.map((m: string, idx: number) => (
                  <li key={idx}>{m}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      {/* 5. Risk & Priority Fixes */}
      {severityData.length > 0 && (
        <div className="card mb-8">
          <h2 className="mb-4 text-lg font-semibold">Risk Breakdown</h2>
          <SeverityPieChart data={severityData} />
        </div>
      )}

      {priorityFixes.length > 0 && (
        <div className="card mb-8">
          <div className="mb-4 flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-red-500" />
            <h2 className="text-lg font-semibold">Priority Fixes & Action Items</h2>
          </div>
          <div className="space-y-4">
            {priorityFixes.map((fix, i) => (
              <div key={i} className="rounded-lg border border-slate-200 p-4 transition hover:border-slate-300 dark:border-slate-700 dark:hover:border-slate-600">
                <div className="flex items-center gap-2">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${getSeverityColor(fix.severity)}`}>
                    {fix.severity}
                  </span>
                  <span className="text-xs text-slate-500">{fix.category}</span>
                </div>
                <h3 className="mt-2 font-medium text-slate-900 dark:text-white">{fix.title}</h3>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{fix.description}</p>
                <div className="mt-3 rounded bg-brand-50/70 p-2.5 text-sm text-brand-900 dark:bg-brand-950/40 dark:text-brand-200">
                  <strong className="font-semibold text-brand-700 dark:text-brand-400">Actionable Fix: </strong>
                  {fix.recommendation}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 6. Strategic Future Improvements */}
      {improvements.length > 0 && (
        <div className="card mb-8">
          <div className="mb-4 flex items-center gap-2">
            <Zap className="h-5 w-5 text-emerald-500" />
            <h2 className="text-lg font-semibold">Strategic Future Improvements</h2>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {improvements.map((item, i) => (
              <div key={i} className="rounded-lg border border-slate-200 p-4 transition hover:border-brand-500/50 dark:border-slate-700">
                <div className="flex items-center justify-between">
                  <h3 className="font-medium text-slate-900 dark:text-white">{item.title}</h3>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {item.category}
                  </span>
                </div>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{item.description}</p>
                <div className="mt-3 flex items-center gap-1.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                  <span>Impact:</span>
                  <span>{item.impact}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 7. Interactive Custom Manager's Notes & Improvement Suggestions */}
      <div className="card">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileText className="h-5 w-5 text-brand-600" />
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Engineering Manager Notes & Custom Suggestions</h2>
          </div>
          <button
            onClick={handleSaveNotes}
            className="btn-primary flex items-center gap-1.5 text-xs"
          >
            {savedNotes ? <Check className="h-3.5 w-3.5" /> : <Save className="h-3.5 w-3.5" />}
            {savedNotes ? "Saved!" : "Save Notes"}
          </button>
        </div>
        <p className="mb-3 text-xs text-slate-500">
          Add specific instructions, sprint roadmap items, or custom recommendations for your team on this project report.
        </p>
        <textarea
          rows={4}
          className="input font-mono text-sm leading-relaxed"
          placeholder="E.g. 1. Upgrade database connection pooling before Sprint 14.\n2. Prioritize unit test coverage for authentication module.\n3. Integrate Sentry for error tracking."
          value={customNotes}
          onChange={(e) => setCustomNotes(e.target.value)}
        />
      </div>
    </DashboardLayout>
  );
}

