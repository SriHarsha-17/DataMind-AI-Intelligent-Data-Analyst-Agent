export default function DataTable({ columns = [], rows = [], maxRows = 50 }) {
  if (!columns.length || !rows.length) {
    return (
      <div className="text-xs text-slate-500 dark:text-slate-400 py-4 text-center">
        No rows to display.
      </div>
    );
  }

  const visibleRows = rows.slice(0, maxRows);

  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
      <table className="w-full text-left border-collapse text-xs">
        <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 border-b border-slate-200 dark:border-slate-700">
          <tr>
            {columns.map((col) => (
              <th key={col} className="px-3 py-2 font-semibold whitespace-nowrap">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 dark:divide-slate-800 bg-white dark:bg-slate-900">
          {visibleRows.map((row, idx) => (
            <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
              {columns.map((col) => {
                const val = row[col];
                return (
                  <td key={col} className="px-3 py-2 whitespace-nowrap text-slate-700 dark:text-slate-300">
                    {val === null || val === undefined ? (
                      <span className="text-slate-400 italic">null</span>
                    ) : (
                      String(val)
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
