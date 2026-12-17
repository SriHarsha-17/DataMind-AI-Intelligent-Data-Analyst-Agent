import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Send,
  Plus,
  Code2,
  Activity,
  CheckCircle2,
  XCircle,
  Loader2,
  Download,
  FileText,
  Trash2,
  Bot,
  User,
} from 'lucide-react';
import {
  fetchConversations,
  fetchConversationDetail,
  deleteConversation,
  streamAnalyst,
  exportResultsCsv,
  generateReport,
  getReportDownloadUrl,
  extractErrorMessage,
} from '../services/api';
import { useActiveDataset } from '../hooks/useActiveDataset';
import { formatNumber, semanticTypeBadgeColor } from '../utils/formatters';
import ChartRenderer from '../components/ChartRenderer';
import DataTable from '../components/DataTable';
import EmptyState from '../components/EmptyState';

const STARTER_QUESTIONS = [
  'What is the total revenue?',
  'Which product generated the highest sales?',
  'Show the top five products.',
  'Show monthly revenue trend.',
  'Compare sales across different regions.',
];

export default function AnalystPage() {
  const [searchParams] = useSearchParams();
  const { datasets, activeDatasetId, activeDataset, setActiveDatasetId } = useActiveDataset();

  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(() => {
    const q = searchParams.get('conversation');
    return q ? Number(q) : null;
  });
  const [messages, setMessages] = useState([]);

  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState('');

  // Right panel: live agent activity & latest numerical results
  const [liveTrace, setLiveTrace] = useState([]);
  const [latestResult, setLatestResult] = useState(null);
  const [openSqlIds, setOpenSqlIds] = useState({});
  const [generatingPdfId, setGeneratingPdfId] = useState(null);

  const chatEndRef = useRef(null);

  useEffect(() => {
    if (!activeDatasetId) {
      setConversations([]);
      return;
    }
    fetchConversations(activeDatasetId)
      .then((list) => setConversations(list))
      .catch(() => setConversations([]));
  }, [activeDatasetId]);

  useEffect(() => {
    if (!activeConversationId) {
      setMessages([]);
      setLiveTrace([]);
      setLatestResult(null);
      return;
    }
    fetchConversationDetail(activeConversationId)
      .then((detail) => {
        setMessages(detail.messages || []);
        const lastAssistant = [...(detail.messages || [])]
          .reverse()
          .find((m) => m.role === 'assistant');
        if (lastAssistant) {
          setLiveTrace(lastAssistant.agent_trace_json || []);
          setLatestResult({
            columns: lastAssistant.result_preview_json?.columns || [],
            rows: lastAssistant.result_preview_json?.rows || [],
            numerical_summary: lastAssistant.insight_json?.numerical_summary || {},
          });
        }
      })
      .catch((err) => setError(extractErrorMessage(err)));
  }, [activeConversationId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, asking]);

  const handleNewConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setLiveTrace([]);
    setLatestResult(null);
    setError('');
  };

  const handleDeleteConversation = async (e, convId) => {
    e.stopPropagation();
    try {
      await deleteConversation(convId);
      setConversations((prev) => prev.filter((c) => c.id !== convId));
      if (activeConversationId === convId) {
        handleNewConversation();
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAsk = async (qOverride) => {
    const qText = (qOverride ?? question).trim();
    if (!qText || !activeDatasetId || asking) return;

    setError('');
    if (!qOverride) setQuestion('');
    setAsking(true);
    setLiveTrace([{ step: 'Understanding question', status: 'running', detail: qText }]);

    const optimisticUserMsg = {
      id: `temp-u-${Date.now()}`,
      role: 'user',
      content: qText,
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      await streamAnalyst(
        {
          dataset_id: activeDatasetId,
          question: qText,
          conversation_id: activeConversationId,
        },
        {
          onStage: (stage) => {
            setLiveTrace((prev) => {
              const filtered = prev.filter((s) => s.status !== 'running');
              return [...filtered, stage];
            });
          },
          onResult: async (res) => {
            setActiveConversationId(res.conversation_id);
            setLiveTrace(res.agent_trace || []);
            setLatestResult({
              columns: res.result_columns || [],
              rows: res.result_rows || [],
              numerical_summary: res.numerical_summary || {},
              analysis_id: res.analysis_id,
            });
            const assistantMsg = {
              id: res.message_id,
              role: 'assistant',
              content: res.direct_answer,
              sql_query: res.sql_query,
              result_preview_json: {
                columns: res.result_columns,
                rows: res.result_rows,
              },
              chart_config_json: res.chart_config,
              insight_json: {
                direct_answer: res.direct_answer,
                business_explanation: res.business_explanation,
                numerical_summary: res.numerical_summary,
                follow_up_questions: res.follow_up_questions,
                status: res.status,
              },
              agent_trace_json: res.agent_trace,
              execution_time_ms: res.execution_time_ms,
              analysis_id: res.analysis_id,
            };
            setMessages((prev) => [...prev, assistantMsg]);
            const updatedConvs = await fetchConversations(activeDatasetId);
            setConversations(updatedConvs);
          },
          onError: (err) => {
            setError(err?.detail || 'Analysis stream failed.');
          },
        }
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAsking(false);
    }
  };

  const handleGeneratePdf = async (msg) => {
    if (!activeDatasetId) return;
    setGeneratingPdfId(msg.id);
    try {
      const report = await generateReport({
        dataset_id: activeDatasetId,
        analysis_id: msg.analysis_id || latestResult?.analysis_id || null,
      });
      window.open(getReportDownloadUrl(report.id), '_blank');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGeneratingPdfId(null);
    }
  };

  if (!datasets.length) {
    return (
      <EmptyState
        icon={Bot}
        title="No datasets available"
        description="Upload a CSV or Excel dataset in the Datasets page before using the AI Analyst."
      />
    );
  }

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col lg:flex-row gap-4">
      {/* LEFT PANEL: Dataset Selector, Columns, Conversation History */}
      <div className="w-full lg:w-64 shrink-0 flex flex-col gap-4 overflow-y-auto">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5 space-y-3">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
              Active Dataset
            </label>
            <select
              value={activeDatasetId || ''}
              onChange={(e) => {
                setActiveDatasetId(Number(e.target.value));
                handleNewConversation();
              }}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-900 dark:text-white"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.row_count} rows)
                </option>
              ))}
            </select>
          </div>

          {activeDataset && (
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                Columns ({activeDataset.columns_json.length})
              </div>
              <div className="max-h-44 overflow-y-auto space-y-1 pr-1">
                {activeDataset.columns_json.map((c) => (
                  <div
                    key={c.name}
                    className="flex items-center justify-between text-xs py-0.5 gap-1"
                  >
                    <span className="font-mono text-slate-700 dark:text-slate-300 truncate">
                      {c.name}
                    </span>
                    <span
                      className={`px-1.5 py-0.2 rounded text-[10px] border shrink-0 ${semanticTypeBadgeColor(
                        c.semantic_type
                      )}`}
                    >
                      {c.semantic_type}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Conversation History */}
        <div className="flex-1 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5 flex flex-col min-h-[200px]">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Conversations
            </span>
            <button
              onClick={handleNewConversation}
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
            >
              <Plus className="w-3.5 h-3.5" /> New
            </button>
          </div>
          <div className="flex-1 overflow-y-auto space-y-1">
            {!conversations.length ? (
              <div className="text-xs text-slate-400 py-4 text-center">No saved chats yet.</div>
            ) : (
              conversations.map((conv) => (
                <div
                  key={conv.id}
                  onClick={() => setActiveConversationId(conv.id)}
                  className={`group flex items-center justify-between gap-1 px-2.5 py-2 rounded-lg text-xs cursor-pointer ${
                    activeConversationId === conv.id
                      ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300 font-medium'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  <span className="truncate">{conv.title}</span>
                  <button
                    onClick={(e) => handleDeleteConversation(e, conv.id)}
                    className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-500 p-0.5"
                    title="Delete conversation"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* CENTER PANEL: Chat Interface, Charts, SQL Viewer, Follow-ups */}
      <div className="flex-1 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col min-w-0">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div>
            <h1 className="text-sm font-semibold text-slate-900 dark:text-white">
              AI Data Analyst
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Natural language to verified MySQL queries via LangGraph + NVIDIA Nemotron 3.5 Lightning
            </p>
          </div>
          <button
            onClick={handleNewConversation}
            className="px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            New Chat
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-5">
          {error && (
            <div className="rounded-lg border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/40 px-3 py-2 text-xs text-red-700 dark:text-red-300">
              {error}
            </div>
          )}

          {!messages.length && (
            <div className="py-8 max-w-xl mx-auto text-center space-y-4">
              <div className="w-11 h-11 rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 flex items-center justify-center mx-auto">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  Ask anything about {activeDataset?.name}
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Every answer is computed directly via read-only MySQL queries on your uploaded data.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2">
                {STARTER_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    onClick={() => handleAsk(q)}
                    className="px-3 py-1.5 rounded-full text-xs border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:border-indigo-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => {
            if (msg.role === 'user') {
              return (
                <div key={msg.id} className="flex items-start gap-2.5 justify-end">
                  <div className="rounded-xl bg-indigo-600 text-white px-4 py-2.5 text-sm max-w-[80%]">
                    {msg.content}
                  </div>
                  <div className="w-7 h-7 rounded-full bg-slate-200 dark:bg-slate-700 flex items-center justify-center shrink-0">
                    <User className="w-4 h-4" />
                  </div>
                </div>
              );
            }

            const insight = msg.insight_json || {};
            const preview = msg.result_preview_json || {};
            const cols = preview.columns || [];
            const rows = preview.rows || [];
            const chartCfg = msg.chart_config_json;
            const sqlOpen = openSqlIds[msg.id];

            return (
              <div key={msg.id} className="flex items-start gap-2.5">
                <div className="w-7 h-7 rounded-full bg-indigo-100 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="w-4 h-4" />
                </div>
                <div className="flex-1 min-w-0 space-y-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 p-4">
                  {/* Direct Answer */}
                  <div className="text-sm font-medium text-slate-900 dark:text-white leading-relaxed">
                    {insight.direct_answer || msg.content}
                  </div>

                  {/* Business Explanation */}
                  {insight.business_explanation && (
                    <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                      {insight.business_explanation}
                    </p>
                  )}

                  {/* Chart */}
                  {chartCfg && chartCfg.chart_type !== 'none' && (
                    <ChartRenderer chartConfig={chartCfg} height={260} />
                  )}

                  {/* Result table preview (compact) */}
                  {rows.length > 1 && (
                    <DataTable columns={cols} rows={rows} maxRows={10} />
                  )}

                  {/* Action bar: SQL viewer + CSV export + PDF report */}
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    {msg.sql_query && (
                      <button
                        onClick={() =>
                          setOpenSqlIds((prev) => ({ ...prev, [msg.id]: !prev[msg.id] }))
                        }
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        <Code2 className="w-3.5 h-3.5" />
                        {sqlOpen ? 'Hide SQL' : 'View SQL'}
                      </button>
                    )}
                    {rows.length > 0 && (
                      <button
                        onClick={() => exportResultsCsv(cols, rows, 'datamind_query_results.csv')}
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        <Download className="w-3.5 h-3.5" /> Export CSV
                      </button>
                    )}
                    <button
                      onClick={() => handleGeneratePdf(msg)}
                      disabled={generatingPdfId === msg.id}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-50"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      {generatingPdfId === msg.id ? 'Generating...' : 'PDF Report'}
                    </button>
                    {msg.execution_time_ms !== null && msg.execution_time_ms !== undefined && (
                      <span className="text-[11px] text-slate-400 ml-auto">
                        {msg.execution_time_ms} ms
                      </span>
                    )}
                  </div>

                  {sqlOpen && msg.sql_query && (
                    <pre className="rounded-lg bg-slate-900 text-slate-100 p-3 text-xs font-mono overflow-x-auto">
                      {msg.sql_query}
                    </pre>
                  )}

                  {/* Follow-up suggestions */}
                  {insight.follow_up_questions?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {insight.follow_up_questions.map((fq, idx) => (
                        <button
                          key={idx}
                          onClick={() => handleAsk(fq)}
                          disabled={asking}
                          className="px-2.5 py-1 rounded-full text-[11px] bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:border-indigo-400 hover:text-indigo-600 dark:hover:text-indigo-400"
                        >
                          {fq}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {asking && (
            <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 pl-9">
              <Loader2 className="w-4 h-4 animate-spin text-indigo-600" />
              Running LangGraph SQL & Insight workflow...
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {/* Input box */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleAsk();
          }}
          className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={`Ask a question about ${activeDataset?.name || 'your dataset'}...`}
            disabled={asking}
            className="flex-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3.5 py-2 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            Ask
          </button>
        </form>
      </div>

      {/* RIGHT PANEL: Live Agent Activity & Supporting Numerical Results */}
      <div className="w-full lg:w-72 shrink-0 flex flex-col gap-4 overflow-y-auto">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="flex items-center gap-2 mb-3">
            <Activity className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-200">
              Agent Activity
            </h2>
          </div>
          {!liveTrace.length ? (
            <p className="text-xs text-slate-400">
              Real-time LangGraph execution stages will appear here when you ask a question.
            </p>
          ) : (
            <div className="space-y-2.5">
              {liveTrace.map((item, idx) => (
                <div key={idx} className="flex items-start gap-2 text-xs">
                  {item.status === 'completed' ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                  ) : item.status === 'failed' ? (
                    <XCircle className="w-4 h-4 text-red-500 shrink-0 mt-0.5" />
                  ) : (
                    <Loader2 className="w-4 h-4 text-indigo-500 animate-spin shrink-0 mt-0.5" />
                  )}
                  <div className="min-w-0">
                    <div className="font-medium text-slate-800 dark:text-slate-200">
                      {item.step}
                    </div>
                    {item.detail && (
                      <div className="text-[11px] text-slate-500 dark:text-slate-400 break-words">
                        {item.detail}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex-1">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-200 mb-3">
            Numerical Verification
          </h2>
          {!latestResult || !Object.keys(latestResult.numerical_summary?.metrics || {}).length ? (
            <p className="text-xs text-slate-400">
              Verified numeric summaries (sum, avg, min, max) from SQL results appear here.
            </p>
          ) : (
            <div className="space-y-2.5">
              <div className="text-xs text-slate-500 dark:text-slate-400">
                Rows returned: <span className="font-semibold">{latestResult.rows?.length || 0}</span>
              </div>
              {Object.entries(latestResult.numerical_summary.metrics).map(([col, stats]) => (
                <div
                  key={col}
                  className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-2.5 text-xs"
                >
                  <div className="font-mono font-semibold text-slate-800 dark:text-slate-200 mb-1">
                    {col}
                  </div>
                  <div className="grid grid-cols-2 gap-1 text-[11px] text-slate-600 dark:text-slate-300">
                    <div>Sum: {formatNumber(stats.sum)}</div>
                    <div>Avg: {formatNumber(stats.avg)}</div>
                    <div>Min: {formatNumber(stats.min)}</div>
                    <div>Max: {formatNumber(stats.max)}</div>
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
