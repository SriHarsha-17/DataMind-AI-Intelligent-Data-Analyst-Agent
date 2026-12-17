import { useEffect, useState } from 'react';
import { RefreshCw, CheckCircle2, XCircle, Sun, Moon, Database, Cpu } from 'lucide-react';
import { fetchHealth, extractErrorMessage } from '../services/api';
import { useTheme } from '../hooks/useTheme';

export default function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadHealth = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await fetchHealth();
      setHealth(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHealth();
  }, []);

  const llm = health?.llm;
  const mysql = health?.mysql;

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Settings</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            NVIDIA NIM LLM status, MySQL 8 connection diagnostics, and UI preferences.
          </p>
        </div>
        <button
          onClick={loadHealth}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Status
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900 px-4 py-3 text-sm text-red-700 dark:text-red-300">
          Could not reach backend API: {error}
        </div>
      )}

      {/* NVIDIA NIM LLM Status (never displays API keys) */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              NVIDIA NIM LLM Configuration
            </h2>
          </div>
          {llm && (
            <span
              className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full ${
                llm.connected && llm.model_available
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                  : 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
              }`}
            >
              {llm.connected && llm.model_available ? (
                <>
                  <CheckCircle2 className="w-3.5 h-3.5" /> Connected & Model Ready
                </>
              ) : (
                <>
                  <XCircle className="w-3.5 h-3.5" /> Action Needed
                </>
              )}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3">
            <div className="text-slate-400">Base URL</div>
            <div className="font-mono text-slate-800 dark:text-slate-200 mt-0.5 truncate">
              {llm?.base_url || 'https://integrate.api.nvidia.com/v1'}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3">
            <div className="text-slate-400">Configured Model</div>
            <div className="font-mono text-slate-800 dark:text-slate-200 mt-0.5 truncate">
              {llm?.configured_model || 'nvidia/nemotron-3.5-lightning-30b-a3b'}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3">
            <div className="text-slate-400">API Key Status</div>
            <div className="font-mono text-slate-800 dark:text-slate-200 mt-0.5">
              {llm?.api_key_configured ? 'Configured in .env' : 'Not set'}
            </div>
          </div>
        </div>

        {llm?.error && (
          <div className="text-xs text-amber-700 dark:text-amber-300">{llm.error}</div>
        )}
      </div>

      {/* MySQL Status (never displays passwords) */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              MySQL 8 Database Status
            </h2>
          </div>
          {mysql && (
            <span
              className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full ${
                mysql.connected && mysql.readonly_connected
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                  : 'bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300'
              }`}
            >
              {mysql.connected ? (
                <>
                  <CheckCircle2 className="w-3.5 h-3.5" /> Connected
                </>
              ) : (
                <>
                  <XCircle className="w-3.5 h-3.5" /> Disconnected
                </>
              )}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3">
            <div className="text-slate-400">Host & Database</div>
            <div className="font-mono text-slate-800 dark:text-slate-200 mt-0.5">
              {mysql ? `${mysql.host}:${mysql.port}/${mysql.database}` : 'localhost:3306/datamind_ai'}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3">
            <div className="text-slate-400">App Account</div>
            <div className="font-mono text-slate-800 dark:text-slate-200 mt-0.5">
              {mysql?.app_user || 'datamind_app'} ({mysql?.connected ? 'OK' : 'Offline'})
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3">
            <div className="text-slate-400">Read-Only SQL Agent Account</div>
            <div className="font-mono text-slate-800 dark:text-slate-200 mt-0.5">
              {mysql?.readonly_user || 'datamind_reader'} ({mysql?.readonly_connected ? 'OK' : 'Offline'})
            </div>
          </div>
        </div>

        {mysql?.version && (
          <div className="text-xs text-slate-500">MySQL Server Version: {mysql.version}</div>
        )}
        {(mysql?.error || mysql?.readonly_error) && (
          <div className="text-xs text-red-600 dark:text-red-400">
            {mysql.error || mysql.readonly_error}
          </div>
        )}
      </div>

      {/* Theme Preference */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
          Appearance Theme
        </h2>
        <div className="flex items-center gap-3">
          <button
            onClick={() => setTheme('light')}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border ${
              theme === 'light'
                ? 'border-indigo-500 bg-indigo-50 text-indigo-700'
                : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
          >
            <Sun className="w-4 h-4" /> Light Mode
          </button>
          <button
            onClick={() => setTheme('dark')}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border ${
              theme === 'dark'
                ? 'border-indigo-500 bg-indigo-950/60 text-indigo-300'
                : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
          >
            <Moon className="w-4 h-4" /> Dark Mode
          </button>
        </div>
      </div>
    </div>
  );
}
