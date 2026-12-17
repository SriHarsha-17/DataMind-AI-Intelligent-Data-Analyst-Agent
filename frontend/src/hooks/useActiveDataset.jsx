import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchDatasets } from '../services/api';

const DatasetContext = createContext({
  datasets: [],
  activeDatasetId: null,
  activeDataset: null,
  loadingDatasets: false,
  setActiveDatasetId: () => {},
  refreshDatasets: async () => [],
});

export function DatasetProvider({ children }) {
  const [datasets, setDatasets] = useState([]);
  const [activeDatasetId, setActiveDatasetIdState] = useState(() => {
    const saved = localStorage.getItem('datamind_active_dataset_id');
    return saved ? Number(saved) : null;
  });
  const [loadingDatasets, setLoadingDatasets] = useState(false);

  const setActiveDatasetId = useCallback((id) => {
    const numId = id ? Number(id) : null;
    setActiveDatasetIdState(numId);
    if (numId) {
      localStorage.setItem('datamind_active_dataset_id', String(numId));
    } else {
      localStorage.removeItem('datamind_active_dataset_id');
    }
  }, []);

  const refreshDatasets = useCallback(async () => {
    setLoadingDatasets(true);
    try {
      const list = await fetchDatasets();
      setDatasets(list);
      if (list.length > 0) {
        setActiveDatasetIdState((prev) => {
          const exists = list.some((d) => d.id === prev);
          const next = exists ? prev : list[0].id;
          localStorage.setItem('datamind_active_dataset_id', String(next));
          return next;
        });
      } else {
        setActiveDatasetIdState(null);
        localStorage.removeItem('datamind_active_dataset_id');
      }
      return list;
    } catch {
      return [];
    } finally {
      setLoadingDatasets(false);
    }
  }, []);

  useEffect(() => {
    refreshDatasets();
  }, [refreshDatasets]);

  const activeDataset = datasets.find((d) => d.id === activeDatasetId) || null;

  return (
    <DatasetContext.Provider
      value={{
        datasets,
        activeDatasetId,
        activeDataset,
        loadingDatasets,
        setActiveDatasetId,
        refreshDatasets,
      }}
    >
      {children}
    </DatasetContext.Provider>
  );
}

export function useActiveDataset() {
  return useContext(DatasetContext);
}
