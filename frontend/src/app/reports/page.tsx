"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { DashboardLayout } from "@/components/DashboardLayout";
import { api, ReportSummary } from "@/lib/api";
import { FileText, ArrowRight } from "lucide-react";
import { getScoreColor } from "@/lib/utils";

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getReports().then((r) => setReports(r.items)).finally(() => setLoading(false));
  }, []);

  return (
    <DashboardLayout>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Reports</h1>
        <p className="text-slate-500">All generated engineering analysis reports</p>
      </div>

      {loading ? (
        <p className="text-slate-500">Loading reports...</p>
      ) : reports.length === 0 ? (
        <div className="card text-center py-12">
          <FileText className="mx-auto h-12 w-12 text-slate-400" />
          <p className="mt-4 text-slate-500">No reports yet.</p>
          <Link href="/projects" className="btn-primary mt-4 inline-flex">
            Start an Analysis
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {reports.map((report) => (
            <Link
              key={report.id}
              href={`/reports/${report.id}`}
              className="card flex items-center justify-between transition hover:shadow-md"
            >
              <div className="flex-1">
                <h3 className="font-semibold text-slate-900 dark:text-white">{report.title}</h3>
                <p className="mt-1 text-sm text-slate-500 line-clamp-1">{report.summary}</p>
                <p className="mt-2 text-xs text-slate-400">
                  {new Date(report.created_at).toLocaleString()}
                </p>
              </div>
              <div className="flex items-center gap-4">
                <span className={`text-3xl font-bold ${getScoreColor(report.overall_score)}`}>
                  {report.overall_score.toFixed(0)}
                </span>
                <ArrowRight className="h-5 w-5 text-slate-400" />
              </div>
            </Link>
          ))}
        </div>
      )}
    </DashboardLayout>
  );
}
