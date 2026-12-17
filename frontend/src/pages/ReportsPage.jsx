import { useEffect, useState } from 'react';
import { FileText, Download, Plus } from 'lucide-react';
import {
  fetchReports,
  fetchAnalysisHistory,
  generateReport,
  getReportDownloadUrl,
  getDatasetDownloadUrl,
  extractErrorMessage,
} from '../services/api';
import { useActiveDataset } from '../hooks/useActiveDataset';
import { formatDateTime } from '../utils/formatters';
import EmptyState from '../components/EmptyState';

export default function ReportsPage() {
  const { datasets, activeDatasetId, setActiveDatasetId } = useActiveDataset();
  const [reports, setReports] = useState([]);
  const [analyses, setAnalyses] = useState([]);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState('');
  const [reportTitle, setReportTitle] = useState('');
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');

  const loadData = async () => {
    try {
      const [repList, histList] = await Promise.all([
        fetchReports(),
        activeDatasetId ? fetchAnalysisHistory(activeDatasetId) : Promise.resolve([]),
      ]);
      setReports(repList);
      setAnalyses(histList.filter((a) => a.status === 'success'));
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  useEffect(() => {
    loadData();
  }, [activeDatasetId]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!activeDatasetId) return;
    setGenerating(true);
    setError('');
    try {
      await generateReport({
        dataset_id: activeDatasetId,
        analysis_id: selectedAnalysisId ? Number(selectedAnalysisId) : null,
        title: reportTitle.trim() || undefined,
      });
      setReportTitle('');
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Reports</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Generate downloadable PDF analysis reports with ReportLab and export dataset records as CSV.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900 px-4 py-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Report Generator */}
      <form
        onSubmit={handleGenerate}
        className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4"
      >
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
          Generate New PDF Report
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
              Dataset
            </label>
            <select
              value={activeDatasetId || ''}
              onChange={(e) => setActiveDatasetId(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
              Include Analytical Query (Optional)
            </label>
            <select
              value={selectedAnalysisId}
              onChange={(e) => setSelectedAnalysisId(e.target.value)}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
            >
              <option value="">Latest / Overview Only</option>
              {analyses.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.question.slice(0, 60)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
              Custom Report Title (Optional)
            </label>
            <input
              type="text"
              value={reportTitle}
              onChange={(e) => setReportTitle(e.target.value)}
              placeholder="e.g., Q4 Retail Sales Summary"
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="submit"
            disabled={generating || !activeDatasetId}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
          >
            <Plus className="w-4 h-4" />
            {generating ? 'Generating PDF...' : 'Generate PDF Report'}
          </button>
          {activeDatasetId && (
            <a
              href={getDatasetDownloadUrl(activeDatasetId)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              <Download className="w-4 h-4" />
              Export Active Dataset CSV
            </a>
          )}
        </div>
      </form>

      {/* Reports List */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
          Generated Reports ({reports.length})
        </h2>
        {!reports.length ? (
          <EmptyState
            icon={FileText}
            title="No reports generated yet"
            description="Generate a PDF report above or directly from any AI Analyst response."
          />
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {reports.map((rep) => (
              <div
                key={rep.id}
                className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-0.5 min-w-0">
                  <div className="text-sm font-semibold text-slate-900 dark:text-white">
                    {rep.title}
                  </div>
                  {rep.question && (
                    <div className="text-xs text-slate-600 dark:text-slate-300 truncate">
                      Question: {rep.question}
                    </div>
                  )}
                  <div className="text-[11px] text-slate-400">
                    Dataset #{rep.dataset_id} · Created {formatDateTime(rep.created_at)}
                  </div>
                </div>
                <a
                  href={getReportDownloadUrl(rep.id)}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-900/60 shrink-0"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download PDF
                </a>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
