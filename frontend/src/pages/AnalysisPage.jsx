import { useEffect, useState } from 'react';
import { BarChart3, Sparkles, RefreshCw } from 'lucide-react';
import { fetchDatasetEDA, analyzeDatasetEDA, extractErrorMessage } from '../services/api';
import { useActiveDataset } from '../hooks/useActiveDataset';
import { formatNumber } from '../utils/formatters';
import ChartRenderer from '../components/ChartRenderer';
import EmptyState from '../components/EmptyState';

export default function AnalysisPage() {
  const { datasets, activeDatasetId, setActiveDatasetId } = useActiveDataset();
  const [eda, setEda] = useState(null);
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeDatasetId) {
      setEda(null);
      return;
    }
    setLoading(true);
    setError('');
    fetchDatasetEDA(activeDatasetId)
      .then((res) => setEda(res))
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [activeDatasetId]);

  const handleAnalyzeDataset = async () => {
    if (!activeDatasetId) return;
    setAnalyzing(true);
    setError('');
    try {
      const res = await analyzeDatasetEDA(activeDatasetId);
      setEda(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  if (!datasets.length) {
    return (
      <EmptyState
        icon={BarChart3}
        title="No datasets uploaded"
        description="Upload a dataset first to inspect automatic exploratory data analysis."
      />
    );
  }

  const ov = eda?.overview || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Data Analysis (EDA)</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Automated descriptive statistics, distributions, correlations, and verified findings.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={activeDatasetId || ''}
            onChange={(e) => setActiveDatasetId(Number(e.target.value))}
            className="rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <button
            onClick={handleAnalyzeDataset}
            disabled={analyzing || loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
          >
            {analyzing ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Sparkles className="w-4 h-4" />
            )}
            Analyze Dataset
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900 px-4 py-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Computing EDA profile...</div>
      ) : (
        eda && (
          <>
            {/* Overview KPIs */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              {[
                { label: 'Total Records', value: formatNumber(ov.total_records) },
                { label: 'Total Columns', value: formatNumber(ov.total_columns) },
                { label: 'Missing Values', value: formatNumber(ov.missing_values) },
                { label: 'Duplicate Rows', value: formatNumber(ov.duplicate_records) },
              ].map((item) => (
                <div
                  key={item.label}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4"
                >
                  <div className="text-xs text-slate-500 dark:text-slate-400">{item.label}</div>
                  <div className="text-xl font-semibold text-slate-900 dark:text-white mt-1">
                    {item.value}
                  </div>
                </div>
              ))}
            </div>

            {/* Key Findings */}
            {eda.summary_findings?.length > 0 && (
              <div className="rounded-xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/50 dark:bg-indigo-950/20 p-5">
                <h2 className="text-sm font-semibold text-indigo-900 dark:text-indigo-200 mb-2">
                  Computed Dataset Findings
                </h2>
                <ul className="space-y-1.5 text-sm text-slate-700 dark:text-slate-300 list-disc pl-5">
                  {eda.summary_findings.map((f, idx) => (
                    <li key={idx}>{f}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Numerical Statistics Table */}
            {eda.numerical_stats?.length > 0 && (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
                  Numerical Column Statistics
                </h2>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead className="border-b border-slate-200 dark:border-slate-700 text-slate-500 dark:text-slate-400">
                      <tr>
                        <th className="py-2 pr-4">Column</th>
                        <th className="py-2 pr-4">Count</th>
                        <th className="py-2 pr-4">Mean</th>
                        <th className="py-2 pr-4">Median</th>
                        <th className="py-2 pr-4">Min</th>
                        <th className="py-2 pr-4">Max</th>
                        <th className="py-2">Std Dev</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {eda.numerical_stats.map((s) => (
                        <tr key={s.column}>
                          <td className="py-2 pr-4 font-mono font-medium">{s.column}</td>
                          <td className="py-2 pr-4">{formatNumber(s.count)}</td>
                          <td className="py-2 pr-4">{formatNumber(s.mean)}</td>
                          <td className="py-2 pr-4">{formatNumber(s.median)}</td>
                          <td className="py-2 pr-4">{formatNumber(s.min)}</td>
                          <td className="py-2 pr-4">{formatNumber(s.max)}</td>
                          <td className="py-2">{formatNumber(s.std)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Distribution Visualizations */}
            {eda.distributions?.length > 0 && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {eda.distributions.slice(0, 6).map((dist) => (
                  <ChartRenderer
                    key={dist.column}
                    height={230}
                    chartConfig={{
                      chart_type: 'bar',
                      title: `${dist.column} (${dist.type === 'numeric' ? 'Distribution' : 'Top Values'})`,
                      x_key: dist.type === 'numeric' ? 'range' : 'value',
                      y_keys: ['count'],
                      data: dist.bins,
                    }}
                  />
                ))}
              </div>
            )}

            {/* Missing Values & Correlations */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
                  Missing Value Breakdown
                </h2>
                <div className="space-y-2">
                  {eda.missing_by_column.map((m) => (
                    <div key={m.column} className="flex items-center justify-between text-xs">
                      <span className="font-mono text-slate-700 dark:text-slate-300">{m.column}</span>
                      <span className="text-slate-500">
                        {m.missing_count} ({m.missing_pct}%)
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
                  Correlation Analysis
                </h2>
                {!eda.correlations?.columns?.length ? (
                  <p className="text-xs text-slate-400">
                    Need at least two numerical columns to compute correlations.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {eda.correlations.strong_pairs?.length > 0 && (
                      <div className="space-y-1">
                        <div className="text-xs font-medium text-slate-500">Notable Pairs</div>
                        {eda.correlations.strong_pairs.map((p, idx) => (
                          <div key={idx} className="text-xs text-slate-700 dark:text-slate-300">
                            <span className="font-mono">{p.col_a}</span> &{' '}
                            <span className="font-mono">{p.col_b}</span>: r ={' '}
                            <span className="font-semibold">{p.correlation}</span> ({p.strength})
                          </div>
                        ))}
                      </div>
                    )}
                    <div className="overflow-x-auto">
                      <table className="w-full text-[11px] border-collapse">
                        <thead>
                          <tr className="border-b border-slate-200 dark:border-slate-700">
                            <th className="py-1 pr-2 text-left">Col</th>
                            {eda.correlations.columns.map((c) => (
                              <th key={c} className="py-1 px-1.5 text-right font-mono">
                                {c.slice(0, 8)}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {eda.correlations.matrix.map((row) => (
                            <tr key={row.column} className="border-b border-slate-100 dark:border-slate-800">
                              <td className="py-1 pr-2 font-mono">{row.column}</td>
                              {eda.correlations.columns.map((c) => (
                                <td key={c} className="py-1 px-1.5 text-right">
                                  {Number(row[c]).toFixed(2)}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </>
        )
      )}
    </div>
  );
}
