import { useState, useEffect } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { api } from "../api/client";
import Spinner from "../components/common/Spinner";
import StatisticsFilters from "../components/statistics/StatisticsFilters";
import UniqueUsersChart from "../components/statistics/UniqueUsersChart";
import ConversationsChart from "../components/statistics/ConversationsChart";
import UserMessageSummaryTable from "../components/statistics/UserMessageSummaryTable";

export default function StatisticsPage() {
  const { canViewStatistics } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [summaryData, setSummaryData] = useState(null);
  const [summaryError, setSummaryError] = useState(null);
  const [summaryLoading, setSummaryLoading] = useState(true);

  // Default: 3 weeks, weekly interval
  const getDefaultFilters = () => {
    const end = new Date();
    const start = new Date();
    start.setDate(start.getDate() - 69);
    return {
      start_date: start.toISOString(),
      end_date: end.toISOString(),
      duration: "weekly",
    };
  };

  const [filters, setFilters] = useState(getDefaultFilters());

  if (!canViewStatistics()) {
    return <Navigate to="/complaints" replace />;
  }

  const fetchStatistics = async (filterParams) => {
    setLoading(true);
    setError(null);
    setSummaryLoading(true);
    setSummaryError(null);
    setSummaryData(null);
    try {
      const response = await api.getStatistics(filterParams);
      setData(response.data);
    } catch (err) {
      setError(
        err.response?.status === 403
          ? "You don't have permission to view statistics."
          : "Failed to load statistics. Please try again.",
      );
    } finally {
      setLoading(false);
    }

    try {
      const summaryResponse = await api.getUserMessageSummary(filterParams);
      setSummaryData(summaryResponse.data);
      setSummaryError(null);
    } catch (summaryErr) {
      const serverMsg = summaryErr.response?.data?.error;
      setSummaryError(serverMsg || "Failed to load summary. Please try again.");
      setSummaryData(null);
    } finally {
      setSummaryLoading(false);
    }
  };

  useEffect(() => {
    fetchStatistics(filters);
  }, []);

  const handleFilterChange = (newFilters) => {
    setFilters(newFilters);
    fetchStatistics(newFilters);
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-gray-900">Statistics</h1>

      <StatisticsFilters
        filters={filters}
        onFilterChange={handleFilterChange}
        loading={loading}
      />

      {loading ? (
        <div className="py-24">
          <Spinner size="lg" className="mx-auto" />
          <p className="text-center text-gray-500 mt-4">
            Loading statistics...
          </p>
        </div>
      ) : error ? (
        <div className="bg-white shadow rounded-lg p-6">
          <p className="text-red-600">{error}</p>
          <button
            onClick={() => fetchStatistics(filters)}
            className="mt-4 btn-secondary"
          >
            Try Again
          </button>
        </div>
      ) : data ? (
        <div className="space-y-6">
          <UniqueUsersChart
            data={data.unique_users}
            duration={filters.duration}
          />
          <ConversationsChart
            data={data.conversations}
            duration={filters.duration}
          />
          <UserMessageSummaryTable
            data={summaryData?.user_message_summary}
            error={summaryError}
            loading={summaryLoading}
          />
        </div>
      ) : null}
    </div>
  );
}
