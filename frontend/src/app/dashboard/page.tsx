"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { DashboardLayout } from "@/components/DashboardLayout";
import { ScoreRing } from "@/components/ScoreRing";
import { api, Project, ReportSummary } from "@/lib/api";
import { FolderKanban, FileText, Activity, ArrowRight } from "lucide-react";

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.getProjects(), api.getReports()])
      .then(([p, r]) => {
        setProjects(p.items);
        setReports(r.items);
      })
      .finally(() => setLoading(false));
  }, []);

  const avgScore =
    reports.length > 0
      ? reports.reduce((sum, r) => sum + r.overall_score, 0) / reports.length
      : 0;

  return (
    <DashboardLayout>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Dashboard</h1>
        <p className="text-slate-500">Overview of your engineering analysis activity</p>
      </div>

      <div className="mb-8 grid gap-6 md:grid-cols-3">
        <div className="card flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand-100 text-brand-600 dark:bg-brand-900/30">
            <FolderKanban className="h-6 w-6" />
          </div>
          <div>
            <p className="text-2xl font-bold text-slate-900 dark:text-white">{projects.length}</p>
            <p className="text-sm text-slate-500">Projects</p>
          </div>
        </div>
        <div className="card flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-100 text-emerald-600 dark:bg-emerald-900/30">
            <FileText className="h-6 w-6" />
          </div>
          <div>
            <p className="text-2xl font-bold text-slate-900 dark:text-white">{reports.length}</p>
            <p className="text-sm text-slate-500">Reports Generated</p>
          </div>
        </div>
        <div className="card flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-amber-100 text-amber-600 dark:bg-amber-900/30">
            <Activity className="h-6 w-6" />
          </div>
          <div>
            <p className="text-2xl font-bold text-slate-900 dark:text-white">
              {avgScore > 0 ? avgScore.toFixed(0) : "—"}
            </p>
            <p className="text-sm text-slate-500">Avg Engineering Score</p>
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Recent Reports</h2>
            <Link href="/reports" className="text-sm text-brand-600 hover:underline">
              View all
            </Link>
          </div>
          {loading ? (
            <p className="text-slate-500">Loading...</p>
          ) : reports.length === 0 ? (
            <p className="text-slate-500">No reports yet. Create a project and run an analysis.</p>
          ) : (
            <div className="space-y-3">
              {reports.slice(0, 5).map((report) => (
                <Link
                  key={report.id}
                  href={`/reports/${report.id}`}
                  className="flex items-center justify-between rounded-lg border border-slate-200 p-3 transition hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  <div>
                    <p className="font-medium text-slate-900 dark:text-white">{report.title}</p>
                    <p className="text-xs text-slate-500">
                      {new Date(report.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-lg font-bold text-brand-600">
                      {report.overall_score.toFixed(0)}
                    </span>
                    <ArrowRight className="h-4 w-4 text-slate-400" />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="card flex flex-col items-center justify-center">
          {reports.length > 0 ? (
            <ScoreRing score={reports[0].overall_score} label="Latest Report Score" />
          ) : (
            <div className="text-center">
              <ScoreRing score={0} label="No reports yet" />
              <Link href="/projects" className="btn-primary mt-4">
                Create Your First Project
              </Link>
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}
