import { useEffect, useState } from 'react';
import { Sparkles, CheckCircle2, ArrowRight } from 'lucide-react';
import { cleanDataset, extractErrorMessage } from '../services/api';
import { useActiveDataset } from '../hooks/useActiveDataset';
import ConfirmModal from '../components/ConfirmModal';
import DataTable from '../components/DataTable';
import EmptyState from '../components/EmptyState';

export default function CleaningPage() {
  const { datasets, activeDatasetId, activeDataset, setActiveDatasetId, refreshDatasets } =
    useActiveDataset();

  const [removeDuplicates, setRemoveDuplicates] = useState(true);
  const [numericFill, setNumericFill] = useState('median');
  const [categoricalFill, setCategoricalFill] = useState('mode');
  const [trimWhitespace, setTrimWhitespace] = useState(true);
  const [typeConversions, setTypeConversions] = useState({});

  const [previewData, setPreviewData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const buildPayload = (confirmApply) => ({
    remove_duplicates: removeDuplicates,
    numeric_fill_strategy: numericFill || null,
    categorical_fill_strategy: categoricalFill || null,
    trim_whitespace: trimWhitespace,
    type_conversions: typeConversions,
    confirm_apply: confirmApply,
  });

  const handlePreview = async () => {
    if (!activeDatasetId) return;
    setLoading(true);
    setError('');
    setSuccessMsg('');
    try {
      const res = await cleanDataset(activeDatasetId, buildPayload(false));
      setPreviewData(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeDatasetId) {
      setTypeConversions({});
      handlePreview();
    } else {
      setPreviewData(null);
    }
  }, [activeDatasetId]);

  const handleApplyConfirm = async () => {
    if (!activeDatasetId) return;
    setApplying(true);
    setError('');
    try {
      const res = await cleanDataset(activeDatasetId, buildPayload(true));
      setPreviewData(res);
      setConfirmOpen(false);
      await refreshDatasets();
      setSuccessMsg(
        `Saved cleaned dataset as version v${res.new_version?.version_number}. Original version remains preserved.`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setApplying(false);
    }
  };

  if (!datasets.length) {
    return (
      <EmptyState
        icon={Sparkles}
        title="No datasets uploaded"
        description="Upload a dataset first to inspect quality issues and apply Pandas cleaning."
      />
    );
  }

  const orig = previewData?.original_stats || {};
  const prop = previewData?.proposed_stats || {};
  const previewCols = previewData?.preview_rows?.length
    ? Object.keys(previewData.preview_rows[0])
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Data Cleaning</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Preview Pandas cleaning operations and save cleaned results as a new dataset version.
          </p>
        </div>
        <select
          value={activeDatasetId || ''}
          onChange={(e) => setActiveDatasetId(Number(e.target.value))}
          className="rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          {datasets.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name} (v{d.active_version})
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900 px-4 py-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 dark:bg-emerald-950/40 dark:border-emerald-900 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Recommendations */}
      {previewData?.recommended_operations?.length > 0 && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-2">
            Recommended Cleaning Operations
          </h2>
          <ul className="list-disc pl-5 text-xs text-slate-600 dark:text-slate-300 space-y-1">
            {previewData.recommended_operations.map((rec, idx) => (
              <li key={idx}>{rec}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Options + Before/After Stats */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Cleaning Options
          </h2>

          <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={removeDuplicates}
              onChange={(e) => setRemoveDuplicates(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            Remove duplicate records
          </label>

          <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={trimWhitespace}
              onChange={(e) => setTrimWhitespace(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            Trim leading/trailing whitespace in text columns
          </label>

          <div>
            <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
              Fill Missing Numerical Values
            </label>
            <select
              value={numericFill}
              onChange={(e) => setNumericFill(e.target.value)}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
            >
              <option value="">Do not fill</option>
              <option value="mean">Mean</option>
              <option value="median">Median</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
              Fill Missing Categorical Values
            </label>
            <select
              value={categoricalFill}
              onChange={(e) => setCategoricalFill(e.target.value)}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
            >
              <option value="">Do not fill</option>
              <option value="mode">Mode (Most Frequent)</option>
            </select>
          </div>

          {activeDataset?.columns_json?.length > 0 && (
            <div>
              <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">
                Optional Column Type Conversions
              </label>
              <div className="max-h-36 overflow-y-auto space-y-1.5 pr-1">
                {activeDataset.columns_json.map((col) => (
                  <div key={col.name} className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-mono text-slate-700 dark:text-slate-300 truncate">
                      {col.name}
                    </span>
                    <select
                      value={typeConversions[col.name] || ''}
                      onChange={(e) =>
                        setTypeConversions((prev) => ({ ...prev, [col.name]: e.target.value }))
                      }
                      className="rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2 py-1 text-xs"
                    >
                      <option value="">Keep ({col.semantic_type})</option>
                      <option value="int">Integer</option>
                      <option value="float">Float</option>
                      <option value="str">Text</option>
                      <option value="datetime">Datetime</option>
                    </select>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex items-center gap-2 pt-2">
            <button
              onClick={handlePreview}
              disabled={loading}
              className="px-4 py-2 rounded-lg text-sm font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              {loading ? 'Previewing...' : 'Preview Changes'}
            </button>
            <button
              onClick={() => setConfirmOpen(true)}
              disabled={loading || !previewData}
              className="px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
            >
              Apply Cleaning
            </button>
          </div>
        </div>

        {/* Before vs After Statistics */}
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
            Before vs. After Statistics
          </h2>
          {previewData ? (
            <div className="space-y-3">
              {[
                { label: 'Total Rows', before: orig.row_count, after: prop.row_count },
                { label: 'Total Columns', before: orig.column_count, after: prop.column_count },
                { label: 'Missing Cells', before: orig.missing_count, after: prop.missing_count },
                { label: 'Duplicate Rows', before: orig.duplicate_count, after: prop.duplicate_count },
              ].map((m) => (
                <div
                  key={m.label}
                  className="flex items-center justify-between rounded-lg border border-slate-100 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 px-4 py-3 text-sm"
                >
                  <span className="font-medium text-slate-700 dark:text-slate-300">{m.label}</span>
                  <div className="flex items-center gap-3 font-mono">
                    <span className="text-slate-500">{m.before}</span>
                    <ArrowRight className="w-4 h-4 text-indigo-500" />
                    <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                      {m.after}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs text-slate-400">Click Preview Changes to inspect impact.</div>
          )}
        </div>
      </div>

      {/* Preview Table */}
      {previewData?.preview_rows?.length > 0 && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
            Proposed Cleaned Data Preview (Top 20 Rows)
          </h2>
          <DataTable columns={previewCols} rows={previewData.preview_rows} maxRows={20} />
        </div>
      )}

      <ConfirmModal
        open={confirmOpen}
        title="Confirm Data Cleaning"
        message={`Apply these cleaning operations and store a new version of "${activeDataset?.name}"? Your original uploaded dataset version will remain preserved.`}
        confirmLabel="Save Cleaned Version"
        loading={applying}
        onConfirm={handleApplyConfirm}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
