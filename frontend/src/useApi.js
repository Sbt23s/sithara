import { useCallback, useEffect, useState } from "react";
import api, { errorText } from "./api";

// Loads data from the backend and tells the page: loading? error? data?
export default function useApi(path) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    setError("");
    return api.get(path)
      .then((res) => setData(res.data))
      .catch((err) => setError(errorText(err)))
      .finally(() => setLoading(false));
  }, [path]);

  useEffect(() => { load(); }, [load]);

  return { data, loading, error, reload: load };
}
