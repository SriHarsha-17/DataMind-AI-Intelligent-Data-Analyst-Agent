import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Database,
  Rows3,
  CheckCircle2,
  Upload,
  MessageSquare,
  ArrowRight,
  Bot,
} from 'lucide-react';
import { fetchDashboard, extractErrorMessage } from '../services/api';
import { useActiveDataset } from '../hooks/useActiveDataset';
import { formatDateTime } from '../utils/formatters';
import EmptyState from '../components/EmptyState';

export default function DashboardPage() {
  const navigate = useNavigate();
  const { setActiveDatasetId } = useActiveDataset();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let mounted = true;
    setLoading(true);
    fetchDashboard()
      .then((res) => {
        if (mounted) {
          setData(res);
          setError('');
        }
      })
      .catch((err) => {
        if (mounted) setError(extractErrorMessage(err));
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const stats = [
    {
      label: 'Uploaded Datasets',
      value: data?.total_datasets ?? 0,
      icon: Database,
    },
    {
      label: 'Total Dataset Records',
      value: (data?.total_records ?? 0).toLocaleString(),
      icon: Rows3,
    },
    {
      label: 'Completed Analyses',
      value: data?.completed_analyses ?? 0,
      icon: CheckCircle2,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Overview of your datasets, analytical queries, and recent conversations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate('/datasets')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-700 text-white transition-colors"
          >
            <Upload className="w-4 h-4" />
            Quick Upload
          </button>
          <button
            onClick={() => navigate('/analyst')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors"
          >
            <Bot className="w-4 h-4" />
            Open AI Analyst
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/40 px-4 py-3 text-sm text-amber-800 dark:text-amber-200">
          Backend connection notice: {error}. Check Settings to verify MySQL and NVIDIA LLM status.
        </div>
      )}

      {/* KPI cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {stats.map(({ label, value, icon: Icon }) => (
          <div
            key={label}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex items-center justify-between"
          >
            <div>
              <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</div>
              <div className="text-2xl font-semibold text-slate-900 dark:text-white mt-1">
                {loading ? '—' : value}
              </div>
            </div>
            <div className="w-10 h-10 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
              <Icon className="w-5 h-5" />
            </div>
          </div>
        ))}
      </div>

      {/* Recent datasets & conversations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Recent Datasets
            </h2>
            <button
              onClick={() => navigate('/datasets')}
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline inline-flex items-center gap-1"
            >
              View all <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
          {!data?.recent_datasets?.length ? (
            <EmptyState
              icon={Database}
              title="No datasets uploaded yet"
              description="Upload a CSV or Excel dataset to start exploring and asking questions."
              action={
                <button
                  onClick={() => navigate('/datasets')}
                  className="px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600 text-white hover:bg-indigo-700"
                >
                  Upload Dataset
                </button>
              }
            />
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {data.recent_datasets.map((ds) => (
                <div
                  key={ds.id}
                  onClick={() => {
                    setActiveDatasetId(ds.id);
                    navigate('/datasets');
                  }}
                  className="py-3 flex items-center justify-between cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 px-2 rounded-lg"
                >
                  <div>
                    <div className="text-sm font-medium text-slate-800 dark:text-slate-100">
                      {ds.name}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {ds.row_count.toLocaleString()} rows · {ds.column_count} columns
                    </div>
                  </div>
                  <div className="text-xs text-slate-400">{formatDateTime(ds.created_at)}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Recent Conversations
            </h2>
            <button
              onClick={() => navigate('/analyst')}
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline inline-flex items-center gap-1"
            >
              Open Analyst <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
          {!data?.recent_conversations?.length ? (
            <EmptyState
              icon={MessageSquare}
              title="No conversations yet"
              description="Ask the AI Analyst natural language questions about your active dataset."
            />
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {data.recent_conversations.map((conv) => (
                <div
                  key={conv.id}
                  onClick={() => {
                    setActiveDatasetId(conv.dataset_id);
                    navigate(`/analyst?conversation=${conv.id}`);
                  }}
                  className="py-3 flex items-center justify-between cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 px-2 rounded-lg"
                >
                  <div className="truncate pr-3">
                    <div className="text-sm font-medium text-slate-800 dark:text-slate-100 truncate">
                      {conv.title}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      Dataset #{conv.dataset_id}
                    </div>
                  </div>
                  <div className="text-xs text-slate-400 shrink-0">
                    {formatDateTime(conv.updated_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
