import { useEffect, useRef, useState } from 'react';
import {
  Upload,
  Database,
  Trash2,
  Download,
  Edit3,
  Check,
  X,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
} from 'lucide-react';
import {
  uploadDataset,
  renameDataset,
  deleteDataset,
  fetchDatasetPreview,
  getDatasetDownloadUrl,
  extractErrorMessage,
} from '../services/api';
import { useActiveDataset } from '../hooks/useActiveDataset';
import { formatDateTime, semanticTypeBadgeColor } from '../utils/formatters';
import DataTable from '../components/DataTable';
import ConfirmModal from '../components/ConfirmModal';
import EmptyState from '../components/EmptyState';

export default function DatasetsPage() {
  const { datasets, activeDatasetId, activeDataset, setActiveDatasetId, refreshDatasets } =
    useActiveDataset();

  const fileInputRef = useRef(null);
  const [customName, setCustomName] = useState('');
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const [preview, setPreview] = useState(null);
  const [previewPage, setPreviewPage] = useState(1);
  const [loadingPreview, setLoadingPreview] = useState(false);

  const [editingId, setEditingId] = useState(null);
  const [editingName, setEditingName] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (!activeDatasetId) {
      setPreview(null);
      return;
    }
    setLoadingPreview(true);
    fetchDatasetPreview(activeDatasetId, previewPage, 25)
      .then((res) => setPreview(res))
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoadingPreview(false));
  }, [activeDatasetId, previewPage, activeDataset?.active_version]);

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setSuccessMsg('');
    setUploading(true);
    try {
      const created = await uploadDataset(file, customName.trim() || undefined);
      setCustomName('');
      await refreshDatasets();
      setActiveDatasetId(created.id);
      setPreviewPage(1);
      setSuccessMsg(`Uploaded "${created.name}" (${created.row_count.toLocaleString()} rows).`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleRenameSave = async (id) => {
    if (!editingName.trim()) return;
    try {
      await renameDataset(id, editingName.trim());
      setEditingId(null);
      await refreshDatasets();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteDataset(deleteTarget.id);
      setDeleteTarget(null);
      await refreshDatasets();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Datasets</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload CSV or Excel datasets, inspect column metadata, preview records, and manage versions.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/40 px-4 py-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="rounded-lg border border-emerald-200 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/40 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-300">
          {successMsg}
        </div>
      )}

      {/* Upload card */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <div className="flex flex-col md:flex-row md:items-end gap-4">
          <div className="flex-1">
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              Optional Dataset Name
            </label>
            <input
              type="text"
              value={customName}
              onChange={(e) => setCustomName(e.target.value)}
              placeholder="e.g., Retail Sales 2025"
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
          <div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={handleFileUpload}
              className="hidden"
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
            >
              <Upload className="w-4 h-4" />
              {uploading ? 'Uploading & Profiling...' : 'Upload CSV / Excel'}
            </button>
          </div>
        </div>
        <p className="text-xs text-slate-400 mt-2">
          Supports .csv, .xlsx, and .xls files. Data is validated, profiled, and stored in dedicated MySQL 8 tables.
        </p>
      </div>

      {/* Dataset List */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
          Uploaded Datasets ({datasets.length})
        </h2>
        {!datasets.length ? (
          <EmptyState
            icon={Database}
            title="No datasets found"
            description="Upload your first dataset above (or use sample_datasets/retail_sales_synthetic.csv)."
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {datasets.map((ds) => {
              const isSelected = ds.id === activeDatasetId;
              return (
                <div
                  key={ds.id}
                  onClick={() => {
                    setActiveDatasetId(ds.id);
                    setPreviewPage(1);
                  }}
                  className={`rounded-lg border p-4 cursor-pointer transition-colors ${
                    isSelected
                      ? 'border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/20'
                      : 'border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      {editingId === ds.id ? (
                        <div
                          className="flex items-center gap-1"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <input
                            type="text"
                            value={editingName}
                            onChange={(e) => setEditingName(e.target.value)}
                            className="w-full rounded border border-indigo-400 bg-white dark:bg-slate-800 px-2 py-0.5 text-sm"
                          />
                          <button
                            onClick={() => handleRenameSave(ds.id)}
                            className="p-1 text-emerald-600 hover:bg-emerald-50 rounded"
                          >
                            <Check className="w-4 h-4" />
                          </button>
                          <button
                            onClick={() => setEditingId(null)}
                            className="p-1 text-slate-500 hover:bg-slate-100 rounded"
                          >
                            <X className="w-4 h-4" />
                          </button>
                        </div>
                      ) : (
                        <div className="flex items-center gap-1.5">
                          {isSelected && <CheckCircle2 className="w-4 h-4 text-indigo-600 shrink-0" />}
                          <span className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                            {ds.name}
                          </span>
                        </div>
                      )}
                      <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                        {ds.row_count.toLocaleString()} rows · {ds.column_count} cols · v{ds.active_version}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        Missing: {ds.missing_count} · Duplicates: {ds.duplicate_count}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        {formatDateTime(ds.created_at)}
                      </div>
                    </div>

                    <div
                      className="flex items-center gap-1 shrink-0"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <button
                        onClick={() => {
                          setEditingId(ds.id);
                          setEditingName(ds.name);
                        }}
                        className="p-1.5 rounded-md text-slate-500 hover:text-indigo-600 hover:bg-slate-100 dark:hover:bg-slate-800"
                        title="Rename dataset"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                      </button>
                      <a
                        href={getDatasetDownloadUrl(ds.id)}
                        className="p-1.5 rounded-md text-slate-500 hover:text-indigo-600 hover:bg-slate-100 dark:hover:bg-slate-800"
                        title="Download CSV"
                      >
                        <Download className="w-3.5 h-3.5" />
                      </a>
                      <button
                        onClick={() => setDeleteTarget(ds)}
                        className="p-1.5 rounded-md text-slate-500 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40"
                        title="Delete dataset"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Column Schema & Quality Stats + Paginated Preview */}
      {activeDataset && (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
              Column Schema & Data Quality — {activeDataset.name}
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead className="border-b border-slate-200 dark:border-slate-700 text-slate-500 dark:text-slate-400">
                  <tr>
                    <th className="py-2 pr-4 font-semibold">Column Name</th>
                    <th className="py-2 pr-4 font-semibold">MySQL Type</th>
                    <th className="py-2 pr-4 font-semibold">Semantic Type</th>
                    <th className="py-2 pr-4 font-semibold">Missing</th>
                    <th className="py-2 pr-4 font-semibold">Unique</th>
                    <th className="py-2 font-semibold">Sample Values</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {activeDataset.columns_json.map((col) => (
                    <tr key={col.name}>
                      <td className="py-2 pr-4 font-mono font-medium text-slate-800 dark:text-slate-200">
                        {col.name}
                      </td>
                      <td className="py-2 pr-4 text-slate-500 dark:text-slate-400">{col.mysql_type}</td>
                      <td className="py-2 pr-4">
                        <span
                          className={`inline-block px-2 py-0.5 rounded-full text-[11px] border ${semanticTypeBadgeColor(
                            col.semantic_type
                          )}`}
                        >
                          {col.semantic_type}
                        </span>
                      </td>
                      <td className="py-2 pr-4 text-slate-600 dark:text-slate-300">
                        {col.missing_count}
                      </td>
                      <td className="py-2 pr-4 text-slate-600 dark:text-slate-300">
                        {col.unique_count}
                      </td>
                      <td className="py-2 text-slate-500 dark:text-slate-400 truncate max-w-xs">
                        {(col.sample_values || []).join(', ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <div className="flex items-center justify-between mb-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Dataset Preview
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Table: <span className="font-mono">{activeDataset.active_table_name}</span>
                </p>
              </div>
              {preview && (
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-500">
                    Page {preview.page} of {preview.total_pages} ({preview.total_rows.toLocaleString()} rows)
                  </span>
                  <button
                    onClick={() => setPreviewPage((p) => Math.max(1, p - 1))}
                    disabled={preview.page <= 1}
                    className="p-1.5 rounded border border-slate-200 dark:border-slate-700 disabled:opacity-40"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => setPreviewPage((p) => Math.min(preview.total_pages, p + 1))}
                    disabled={preview.page >= preview.total_pages}
                    className="p-1.5 rounded border border-slate-200 dark:border-slate-700 disabled:opacity-40"
                  >
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
            {loadingPreview ? (
              <div className="py-8 text-center text-xs text-slate-500">Loading preview...</div>
            ) : (
              <DataTable columns={preview?.columns || []} rows={preview?.rows || []} maxRows={25} />
            )}
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Dataset"
        message={`Are you sure you want to permanently delete "${deleteTarget?.name}" and all of its MySQL tables and conversation history?`}
        confirmLabel="Delete Dataset"
        danger
        loading={deleting}
        onConfirm={handleDeleteConfirm}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
